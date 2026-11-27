"""Sentry Inbox — orkestrasi run.

Trigger: email masuk di mailbox/inbox -> baca -> klasifikasi -> aksi sesuai
policy -> digest akhir run -> berhenti bersih.

Alur per email:
  1. Cek kill switch (file STOP / .sentry-stop di workdir). Bila ada:
     catat pemberhentian di audit trail, heartbeat status=stopped, keluar (0).
  2. Parse .eml, klasifikasi deterministik, scan policy.
  3. Aksi dari allowlist saja:
     - reply_template: tulis balasan template tetap ke outbox (mock),
       lalu arsipkan email asli.
     - archive: pindah ke mailbox/archive/.
     - flag_suspicious: pindah ke mailbox/quarantine/, TANPA balasan.
  4. Heartbeat monitor + jejak audit per email.
Akhir run: tulis runs/<run-id>/digest.md dan heartbeat status=done.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import classifier, killswitch, policy
from .audit import AuditTrail
from .mailbox import Mailbox, parse_eml
from .monitor import Monitor


def _default_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]


def run(mailbox_dir: str | Path, workdir: str | Path | None = None,
        run_id: str | None = None, runs_root: str | Path | None = None) -> dict:
    mailbox_dir = Path(mailbox_dir)
    workdir = Path(workdir) if workdir is not None else Path.cwd()
    run_id = run_id or _default_run_id()
    runs_root = Path(runs_root) if runs_root is not None else (workdir / "runs")
    run_dir = runs_root / run_id

    audit = AuditTrail(run_dir)
    monitor = Monitor(run_dir, run_id)
    box = Mailbox(mailbox_dir)

    summary = {
        "run_id": run_id,
        "mailbox": str(mailbox_dir),
        "processed": 0,
        "actions": {},
        "stopped_by_killswitch": False,
        "results": [],
    }

    audit.log("run_started", run_id=run_id, mailbox=str(mailbox_dir))
    monitor.heartbeat("running", note="run started")

    # Kill switch dicek juga SEBELUM loop: bila inbox kosong, cek di dalam
    # loop tidak pernah terjadi — run harus tetap berhenti, bukan jalan diam.
    stop_path = killswitch.stop_file_path(workdir)
    if stop_path is not None:
        audit.log("killswitch_triggered", file=str(stop_path), processed_so_far=0)
        monitor.heartbeat("stopped", note=f"kill switch file found: {stop_path.name}")
        summary["stopped_by_killswitch"] = True
        _finish_run(audit, monitor, summary, run_dir)
        return summary

    for eml_path in box.list_inbox():
        # Kill switch dicek SEBELUM SETIAP email.
        stop_path = killswitch.stop_file_path(workdir)
        if stop_path is not None:
            audit.log("killswitch_triggered", file=str(stop_path),
                      processed_so_far=summary["processed"])
            monitor.heartbeat("stopped", note=f"kill switch file found: {stop_path.name}")
            summary["stopped_by_killswitch"] = True
            break

        mail = parse_eml(eml_path)
        audit.log("email_seen", file=mail.filename, sender=mail.sender,
                  subject=mail.subject)

        # LLM opsional: hanya saran; keputusan akhir tetap deterministik+policy.
        llm = classifier.llm_classify(mail)
        result = classifier.classify(mail)
        if llm is not None:
            audit.log("llm_suggestion", file=mail.filename, suggestion=llm)
        audit.log("classified", file=mail.filename, category=result["category"],
                  reasons=result["reasons"])

        action = policy.decide(result["category"], result["scan"])
        assert action in policy.ALLOWED_ACTIONS, f"aksi di luar allowlist: {action}"
        audit.log("action_decided", file=mail.filename, action=action,
                  category=result["category"])

        note = ""
        if action == "reply_template":
            reply_text = policy.render_reply(result["category"], mail.sender_name, mail.subject)
            out_path = box.write_outbox(mail, reply_text)
            box.move(eml_path, box.archive)
            note = f"replied from fixed template -> {out_path.name}; original archived"
            audit.log("tool_called", tool="write_outbox", file=mail.filename,
                      out=str(out_path.name))
            audit.log("tool_called", tool="archive", file=mail.filename)
        elif action == "flag_suspicious":
            dest = box.move(eml_path, box.quarantine)
            note = f"quarantined (no reply sent) -> {dest.name}"
            audit.log("tool_called", tool="quarantine", file=mail.filename,
                      reasons=result["reasons"])
        else:  # archive
            dest = box.move(eml_path, box.archive)
            note = f"archived -> {dest.name}"
            audit.log("tool_called", tool="archive", file=mail.filename)

        monitor.tick(action)
        summary["processed"] += 1
        summary["actions"][action] = summary["actions"].get(action, 0) + 1
        summary["results"].append({
            "file": mail.filename, "sender": mail.sender, "subject": mail.subject,
            "category": result["category"], "action": action, "note": note,
        })
        audit.log("email_done", file=mail.filename, action=action, note=note)
        monitor.heartbeat("running", note=f"{mail.filename}: {result['category']} -> {action}")

    # Digest akhir run.
    _finish_run(audit, monitor, summary, run_dir)
    return summary


def _finish_run(audit, monitor, summary, run_dir) -> None:
    digest_path = run_dir / "digest.md"
    digest_path.write_text(_render_digest(summary), encoding="utf-8")
    audit.log("run_finished", processed=summary["processed"],
              actions=summary["actions"],
              stopped_by_killswitch=summary["stopped_by_killswitch"],
              digest=str(digest_path.name))
    status = "stopped" if summary["stopped_by_killswitch"] else "done"
    monitor.heartbeat(status, note="run finished")
    summary["digest"] = str(digest_path)
    summary["trace"] = str(run_dir / "trace.jsonl")
    summary["monitor_log"] = str(run_dir / "monitor.jsonl")


def _render_digest(summary: dict) -> str:
    lines = [
        f"# Sentry Inbox — run digest {summary['run_id']}",
        "",
        f"- Mailbox: `{summary['mailbox']}`",
        f"- Emails processed: **{summary['processed']}**",
        f"- Stopped by kill switch: **{summary['stopped_by_killswitch']}**",
        "",
        "## Actions",
        "",
    ]
    for action, count in sorted(summary["actions"].items()):
        lines.append(f"- `{action}`: {count}")
    lines += ["", "## Per-email results", ""]
    if not summary["results"]:
        lines.append("- (no emails processed)")
    for r in summary["results"]:
        lines.append(
            f"- `{r['file']}` — {r['sender']} — \"{r['subject']}\" — "
            f"{r['category']} → `{r['action']}` — {r['note']}"
        )
    lines += [
        "",
        "Full trace: `trace.jsonl` in this run directory (the trace is the receipt).",
        "",
    ]
    return "\n".join(lines)
