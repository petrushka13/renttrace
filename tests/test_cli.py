import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_cli_creates_both_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "reports"
            result = subprocess.run(
                [sys.executable, "-m", "renttrace", "data/portfolio.json", "--output-dir", str(output)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("840,000 KZT", result.stdout)
            data = json.loads((output / "audit.json").read_text())
            self.assertEqual(data["summary"]["outstanding"], 840_000)
            self.assertIn("840,000 ₸", (output / "audit.html").read_text())

    def test_cli_reports_invalid_json_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.json"
            source.write_text('{"unclosed":', encoding="utf-8")
            output = Path(directory) / "reports"
            result = subprocess.run(
                [sys.executable, "-m", "renttrace", str(source), "--output-dir", str(output)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("RentTrace:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output.exists())
