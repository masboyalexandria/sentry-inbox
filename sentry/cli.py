"""CLI: python -m sentry run --mailbox mailbox --run-id <id>

Perintah:
  python -m sentry run [--mailbox DIR] [--run-id ID] [--runs-dir DIR]
  python -m sentry --help
"""

from __future__ import annotations

import argparse
import json
import sys

from .agent import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentry", description="Sentry Inbox — autonomous inbox triage agent (sandbox).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run one unattended triage pass over a mailbox.")
    p_run.add_argument("--mailbox", default="mailbox", help="Mailbox root dir (default: mailbox)")
    p_run.add_argument("--run-id", default=None, help="Run id (default: auto timestamp)")
    p_run.add_argument("--runs-dir", default=None, help="Runs output dir (default: ./runs)")
    p_run.add_argument("--workdir", default=None, help="Workdir for kill-switch flag check (default: cwd)")

    args = parser.parse_args(argv)

    if args.command == "run":
        summary = run(
            mailbox_dir=args.mailbox,
            workdir=args.workdir,
            run_id=args.run_id,
            runs_root=args.runs_dir,
        )
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
