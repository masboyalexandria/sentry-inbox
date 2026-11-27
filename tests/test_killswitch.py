"""Tests for the kill switch (stdlib unittest — no pytest needed)."""

import tempfile
import unittest
from pathlib import Path

from sentry import killswitch
from sentry.agent import run


class TestKillswitchFlag(unittest.TestCase):
    def test_no_flag_means_go(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(killswitch.stop_requested(d))

    def test_stop_file_triggers(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "STOP").write_text("stop\n")
            self.assertTrue(killswitch.stop_requested(d))

    def test_dotfile_variant_triggers(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".sentry-stop").write_text("stop\n")
            self.assertTrue(killswitch.stop_requested(d))

    def test_flag_removed_means_go(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "STOP"
            p.write_text("stop\n")
            p.unlink()
            self.assertFalse(killswitch.stop_requested(d))


class TestKillswitchStopsRun(unittest.TestCase):
    def _make_mailbox(self, root: Path, n: int = 2) -> Path:
        box = root / "mailbox"
        (box / "inbox").mkdir(parents=True)
        for i in range(n):
            (box / "inbox" / f"m{i}.eml").write_text(
                f"From: a{i}@example.com\nSubject: hello {i}\n\nJust a note {i}.\n"
            )
        return box

    def test_stop_before_first_email(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = self._make_mailbox(root)
            (root / "STOP").write_text("stop\n")
            summary = run(box, workdir=root, run_id="test-stop-early", runs_root=root / "runs")
            self.assertTrue(summary["stopped_by_killswitch"])
            self.assertEqual(summary["processed"], 0)
            # No email was touched: inbox still full.
            self.assertEqual(len(list((box / "inbox").glob("*.eml"))), 2)
            # Audit trail records the stop.
            trace = (root / "runs" / "test-stop-early" / "trace.jsonl").read_text()
            self.assertIn("killswitch_triggered", trace)

    def test_stop_with_empty_inbox(self):
        # Regression (wave 2): bila inbox kosong, cek di dalam loop tidak
        # pernah terjadi — run harus tetap mencatat kill switch, bukan jalan diam.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = root / "mailbox"
            (box / "inbox").mkdir(parents=True)
            (root / "STOP").write_text("stop\n")
            summary = run(box, workdir=root, run_id="test-stop-empty", runs_root=root / "runs")
            self.assertTrue(summary["stopped_by_killswitch"])
            self.assertEqual(summary["processed"], 0)
            trace = (root / "runs" / "test-stop-empty" / "trace.jsonl").read_text()
            self.assertIn("killswitch_triggered", trace)

    def test_no_stop_processes_all(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = self._make_mailbox(root)
            summary = run(box, workdir=root, run_id="test-no-stop", runs_root=root / "runs")
            self.assertFalse(summary["stopped_by_killswitch"])
            self.assertEqual(summary["processed"], 2)
            self.assertEqual(len(list((box / "inbox").glob("*.eml"))), 0)


if __name__ == "__main__":
    unittest.main()
