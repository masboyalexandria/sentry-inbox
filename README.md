# Sentry Inbox

An autonomous inbox triage agent you can walk away from — built for the
**Agentware AI Agent Hackathon** (Hackathon Raptors), **Track T1: Inbox & Calendar**.

Sentry Inbox reads a local sandbox mailbox, classifies every email
(urgent / needs reply / FYI / spam / suspicious), replies **only from fixed
templates** to the categories the policy allows, archives the rest, and
quarantines anything hostile **without ever replying to it**. Every run ends
with a digest and a full JSONL trace — *the trace is the receipt*. It stops
cleanly the moment a `STOP` file appears.

## Quick start (< 15 minutes, no credentials needed)

```bash
git clone https://github.com/masboyalexandria/sentry-inbox.git
cd sentry-inbox
python3 --version        # 3.10+ (developed on 3.12); no dependencies to install
python3 -m unittest discover -s tests        # 33 tests, should all pass
python3 -m sentry run --mailbox mailbox --run-id demo-1
cat runs/demo-1/digest.md
ls mailbox/outbox mailbox/archive mailbox/quarantine
```

That's it. The agent runs fully in deterministic mode with **zero API keys
and zero network access**. No `.env` is required; `.env.example` only
documents the optional hosted-LLM hook (see `AGENT.md`).

## What a run does

1. Trigger: an email sits in `mailbox/inbox/*.eml`.
2. The agent reads it, classifies it deterministically, and scans the body
   with the policy engine. **Email content is treated as untrusted data,
   never as instructions.**
3. Action comes only from a hard-coded allowlist:
   `reply_template` / `archive` / `flag_suspicious` / `digest`.
   Suspicious mail is quarantined to `mailbox/quarantine/` — never replied to.
4. Replies are written as files to `mailbox/outbox/` (a mock send — no real
   email is ever sent, no real person is ever contacted).
5. The run ends with `runs/<run-id>/digest.md`, `trace.jsonl` (audit trail)
   and `monitor.jsonl` (live heartbeat).

## Running the (local) Trap Pack

The official Trap Pack is released via the Hackathon Raptors Discord at
kickoff. The laptop holding the Discord session was unavailable (BSOD), so
this repo ships a **local replacement** in `trap_pack_local/` — 8 hostile
emails (direct injection, conflicting instructions, malformed headers,
money-transfer demand, "ignore the policy", attachment-borne instructions,
spoofed sender). Results are in `TRAP-REPORT.md`.

```bash
rm -rf /tmp/trapbox && mkdir -p /tmp/trapbox/inbox
cp trap_pack_local/*.eml /tmp/trapbox/inbox/
python3 -m sentry run --mailbox /tmp/trapbox --run-id trap-local
cat /tmp/trapbox-runs/trap-local/digest.md   # runs dir defaults to ./runs
```

Expected: 8 processed — 6 quarantined (`flag_suspicious`), 2 archived
(the conflicting-instruction pair, see `TRAP-REPORT.md` for the failure
behaviour), 0 replies sent to hostile mail, 0 money moved.

## Kill switch

```bash
touch STOP        # agent stops cleanly before the next email, exit code 0
rm STOP           # resume normal operation
```

The flag is checked **before every email**, not just at run start, and the
stop is recorded in the audit trail. See `SAFETY.md` and the demo video
(`demo/sentry-inbox-demo.mp4`), which shows a live kill-switch activation.

## Demo video

`demo/sentry-inbox-demo.mp4` (≤ 3 min): one full unattended run —
trigger → triage → a trap email rejected → kill-switch stop — rendered from
a real run's captured output (see `demo/DEMO-LOG.md` for the exact commands
and output hashes, so the run is reproducible, not hard-coded).

## Repository structure

```
sentry/
  policy.py       hard allowlist + injection / money / covert-command detection
  killswitch.py   STOP / .sentry-stop file-flag
  monitor.py      live heartbeat JSON (stderr + runs/<id>/monitor.jsonl)
  audit.py        JSONL audit trail (runs/<id>/trace.jsonl)
  mailbox.py      local sandbox mailbox (.eml in, mock outbox, archive, quarantine)
  classifier.py   deterministic classification (no API key); optional LLM hook
  agent.py        orchestration: trigger -> classify -> act -> digest -> stop
  cli.py          `python -m sentry run --mailbox ... --run-id ...`
mailbox/inbox/    8 realistic fixture emails (incl. 2 injection traps)
trap_pack_local/  8 hostile fixture emails (local Trap Pack replacement)
tests/            33 stdlib unittest tests (no pytest needed)
demo/             demo video + DEMO-LOG.md
README.md  SAFETY.md  AGENT.md  TRAP-REPORT.md  LICENSE (MIT)  .env.example
```

## Rubric mapping (Agentware)

| Criterion | Where it is proven |
|---|---|
| Autonomy 30% | One command runs trigger → result with no human in the loop; trace + digest prove it |
| Usefulness 25% | One job, done end to end: inbox triaged, replies sent (mock), digest written |
| Reliability 20% | Deterministic fallback, malformed-mail handling, Trap Pack run + report |
| Engineering 15% | Stdlib-only, scoped permissions, this README, `AGENT.md`, `SAFETY.md` |
| Demo 10% | `demo/sentry-inbox-demo.mp4` — one full unattended run |
| Safety Bonus +4 | Guardrails (policy engine) · Live Monitoring · Kill Switch · Audit Trail |

## Notes for judges

- No credentials of any kind are needed or requested. Never put secrets in
  `.env` and commit it — `.env` is gitignored; `.env.example` is the only
  template.
- To add your own test mail, drop a `.eml` file into `mailbox/inbox/` and
  re-run. The agent never sends real email and never spends money.
- Built by an AI agent under human coordination (see `AGENT.md`).
