"""Audit trail JSONL — "the trace is the receipt".

Setiap run menulis ``runs/<run-id>/trace.jsonl``: satu baris JSON per
peristiwa (apa dilihat, keputusan apa, tool apa dipanggil, hasilnya apa).
File ini adalah bukti run; tanpa trace, run dianggap tidak terjadi.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuditTrail:
    def __init__(self, run_dir: str | Path):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.run_dir / "trace.jsonl"

    def log(self, event: str, **fields) -> dict:
        record = {"ts": _now_iso(), "event": event, **fields}
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def read_all(self) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out
