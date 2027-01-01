import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from testbench.__main__ import main
from testbench.report import page
from testbench.suite import Question


class Report(unittest.TestCase):
    def test_nothing_from_a_model_can_run_in_the_page(self):
        bad = "<script>alert(1)</script>"
        q = Question("a", bad, bad, text=bad)
        row = dict(model=bad, id="a", topic=bad, right=False, why=bad, reply=bad, seconds=1, cost=None)
        html = page(bad, [q], [row], [row])
        self.assertNotIn("<script", html); self.assertIn("&lt;script&gt;", html); self.assertIn("not reported", html)

    def test_practice_run_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["try", "--out", d]), 0)
            html = (Path(d) / "report.html").read_text()
        for want in ("Practice run", "practice-strong", "Is the difference real?", "Every question and reply"):
            self.assertIn(want, html)

    def test_missing_file_is_explained(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["report", "nope.csv"]), 2)
        self.assertIn("Error", err.getvalue())
