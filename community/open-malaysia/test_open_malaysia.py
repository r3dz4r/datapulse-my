"""Offline regression suite: no network, no production writes."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from freshness import assess
from collect_fuel import collect
from verify_evidence import verify

HERE = Path(__file__).resolve().parent
CHECKED = "2026-12-31T00:00:00+08:00"
CSV = b"series_type,date,diesel_skds,diesel_budi\nlevel,2026-12-24,1.88,2.10\nlevel,2026-12-31,1.88,2.10\n"


class FreshnessTests(unittest.TestCase):
    def test_boundaries(self):
        for observed, expected in [
            ("2026-12-29T00:00:00+08:00", ("stale", 48)),
            ("2026-12-30T00:00:00+08:00", ("fresh", 24)),
            ("2026-12-30T16:00:00Z", ("fresh", 0)),
            ("2027-01-01T00:00:00+08:00", ("unknown", -24)),
            (None, ("unknown", None)),
        ]:
            with self.subTest(observed=observed):
                actual = assess(observed, CHECKED, 24)
                self.assertEqual((actual["status"], actual["age_hours"]), expected)

    def test_bad_thresholds(self):
        for value in (True, False, 0, -1, float("inf"), float("-inf"), float("nan"), "24", None, [], {}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                assess(None, CHECKED, value)

    def test_bad_observed(self):
        for value in (0, False, "", [], {}, "garbage", "2026-12-30T00:00:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                assess(value, CHECKED, 24)

    def test_bad_checked_even_if_missing_observed(self):
        for value in (None, 0, "", "bad", "2026-12-31T00:00:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                assess(None, value, 24)

    def test_cli_rejects_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "input.json"
            for raw in ('{"observed":null,"checked":"bad","max_hours":24}',
                        '{"observed":null,"checked":"2026-12-31T00:00:00Z","max_hours":1e309}',
                        '{"observed":0,"checked":"2026-12-31T00:00:00Z","max_hours":24}',
                        '{"observed":null,"checked":"2026-12-31T00:00:00Z","max_hours":true}',
                        '[]', '{}', '{invalid'):
                with self.subTest(raw=raw):
                    f.write_text(raw)
                    r = subprocess.run([sys.executable, str(HERE / "freshness.py"), str(f)],
                                       capture_output=True, text=True)
                    self.assertEqual(r.returncode, 2)
                    self.assertIn("Error:", r.stderr)
                    self.assertNotIn("Traceback", r.stderr)
                    self.assertEqual(r.stdout, "")

    def test_cli_fixture(self):
        r = subprocess.run([sys.executable, str(HERE / "freshness.py"), str(HERE / "sample.json")],
                           capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r.stdout)["status"], "stale")


class CollectorTests(unittest.TestCase):
    def fake_response(self, raw=CSV, status=200):
        r = MagicMock()
        response = r.return_value.__enter__.return_value
        response.status = status
        response.read.return_value = raw
        return r

    def test_capture_status_hash_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp, patch("collect_fuel.urlopen", self.fake_response()):
            folder = collect(Path(tmp))
            second = collect(Path(tmp))
            self.assertNotEqual(folder, second)
            evidence = json.loads((folder / "evidence.json").read_text())
            self.assertEqual(evidence["http_status"], 200)
            self.assertEqual(evidence["sha256"], hashlib.sha256(CSV).hexdigest())
            self.assertEqual(evidence["publication_freshness"], "unknown")
            self.assertEqual(evidence["rows"], 2)
            self.assertEqual(evidence["latest_effective_date"], "2026-12-31")
            self.assertTrue(evidence["retrieved_myt"].endswith("+08:00"))
            self.assertEqual(evidence["license"], "CC BY 4.0")
            self.assertEqual(verify(folder)["bytes"], len(CSV))
            (folder / "source.csv").write_bytes(CSV + b"\n")
            with self.assertRaises(ValueError):
                verify(folder)

    def test_reject_non_200(self):
        with tempfile.TemporaryDirectory() as tmp, patch("collect_fuel.urlopen", self.fake_response(status=206)):
            with self.assertRaises(ValueError):
                collect(Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_malformed_csv(self):
        for raw in (b"date\n", b"series_type,date\nlevel,no-date\n",
                    b"series_type,date\nlevel,2026-12-31,extra\n",
                    b"series_type,date,date\nlevel,2026-12-31,2026-12-31\n"):
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as tmp, patch("collect_fuel.urlopen", self.fake_response(raw)):
                with self.assertRaises(ValueError):
                    collect(Path(tmp))
                self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
