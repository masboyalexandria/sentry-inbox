"""Live monitoring: heartbeat JSON per email yang diproses + awal/akhir run.

Heartbeat ditulis ke stderr (supaya stdout tetap JSON ringkasan run yang
bersih untuk dipipe) DAN ke ``runs/<run-id>/monitor.jsonl`` sehingga
pengawas luar bisa mengikuti run tanpa menyentuh mailbox.
Status: running / stopped / done.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Monitor:
    def __init__(self, run_dir: str | Path, run_id: str):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.path = self.run_dir / "monitor.jsonl"
        self.processed = 0
        self.actions: dict[str, int] = {}

    def heartbeat(self, status: str, note: str = "") -> dict:
        record = {
            "ts": _now_iso(),
            "run_id": self.run_id,
            "status": status,
            "processed": self.processed,
            "actions": dict(self.actions),
            "note": note,
        }
        line = json.dumps(record, ensure_ascii=False)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        print(f"[monitor] {line}", file=sys.stderr, flush=True)
        return record

    def tick(self, action: str) -> None:
        self.processed += 1
        self.actions[action] = self.actions.get(action, 0) + 1
