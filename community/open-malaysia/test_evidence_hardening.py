"""Independent adversarial regression for OPEN-MY-004; no live network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from collect_fuel import collect
from evidence_core import MAX_JSON, MAX_DEPTH, strict_object, manifest, render_report
from freshness import assess
from verify_evidence import verify

HERE = Path(__file__).resolve().parent
CSV = b"series_type,date,diesel_skds,diesel_budi\nlevel,2026-12-24,2.15,2.10\nlevel,2026-12-31,2.15,2.10\n"


class StrictInput(unittest.TestCase):
    def test_timestamp_syntax(self):
        for value in ("2026-12-30T21:45:00+00:99", "2026-12-30T22:45:00Z:30",
                      "2026-12-30T22:45:00+24:00", "2026-12-30 22:45:00Z",
                      "2026-12-30T22:45:00Z\n", "2026-02-30T22:45:00Z",
                      "2026-12-30T22:45:00+08:00:01"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                assess(value, "2026-12-31T00:00:00Z", 24)
        self.assertEqual(assess("2026-12-31T08:00:00.123456+08:00",
                                "2026-12-31T00:00:00.123456Z", 24)["status"], "fresh")

    def test_json_limits(self):
        for raw in (b'{"a":{"x":1,"x":2}}', b'{"x":1,"x":1}', b'{"x":NaN}',
                    b'{"x":1e309}', b'null', b'[]', b'\xff',
                    b'{"a":'+b'['*1100+b'0'+b']'*1100+b'}',
                    b'{"a":"' + b'x'*MAX_JSON + b'"}'):
            with self.subTest(raw=raw[:30]), self.assertRaises(ValueError):
                strict_object(raw)
        self.assertEqual(strict_object(b'{"a":"[[[\\\"{{"}'), {"a": '[[["{{'})
        raw=b'{"a":'+b'['*(MAX_DEPTH-1)+b'0'+b']'*(MAX_DEPTH-1)+b'}'
        self.assertIn("a",strict_object(raw))

    def test_cli_clean_rejection(self):
        for raw in (b'['*1100+b']'*1100, b'{"observed":null,"observed":0}',
                    b'{"observed":"2026-12-30T21:45:00+00:99","checked":"2026-12-31T00:00:00Z","max_hours":24}'):
            with self.subTest(raw=raw[:30]), tempfile.TemporaryDirectory() as tmp:
                file=Path(tmp)/"fixture.json"; file.write_bytes(raw)
                run=subprocess.run([sys.executable,str(HERE/"freshness.py"),str(file)],capture_output=True,text=True)
                self.assertEqual(run.returncode,2)
                self.assertFalse(run.stdout)
                self.assertNotIn("Traceback",run.stderr)


class Bundle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.evidence=manifest(CSV,"2026-12-31T11:00:00+00:00","2026-12-31T19:00:00+08:00")
        self.write(self.evidence)

    def write(self,evidence):
        (self.folder/"source.csv").write_bytes(CSV)
        (self.folder/"evidence.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
        (self.folder/"REPORT.md").write_bytes(render_report(evidence))

    def test_valid_bundle_and_anchor(self):
        result=verify(self.folder); self.assertTrue(result["verified"])
        self.assertIsNone(result["external_digest_match"])
        self.assertEqual(result["source_authenticity"],"not_established")
        self.assertTrue(verify(self.folder,result["bundle_sha256"])["external_digest_match"])

    def test_mutate_each_claim_even_with_rewritten_report(self):
        # Fixed/derived fields reject coordinated edits; timestamps checked separately.
        edits={"source":"https://example.invalid/","catalogue":"other","publisher":"other",
               "license":"CC0","license_url":"other","http_status":404,"sha256":"0"*64,
               "bytes":1,"rows":2.0,"columns":["date"],"earliest_effective_date":"2099-01-01",
               "latest_effective_date":"2099-01-01","publication_freshness":"fresh","limitation":"none",
               "retrieved_utc":"invalid","retrieved_myt":"2026-12-31T19:01:00+08:00"}
        for field,value in edits.items():
            with self.subTest(field=field):
                self.write({**self.evidence,field:value})
                with self.assertRaises(ValueError): verify(self.folder)

    def test_report_only_and_clock_only(self):
        (self.folder/"REPORT.md").write_bytes(b"altered")
        with self.assertRaises(ValueError): verify(self.folder)
        self.write(self.evidence)
        e={**self.evidence,"retrieved_utc":"2026-12-31T11:01:00Z","retrieved_myt":"2026-12-31T19:01:00+08:00"}
        (self.folder/"evidence.json").write_text(json.dumps(e))
        with self.assertRaises(ValueError): verify(self.folder)

    def test_coordinated_clock_edit_needs_external_anchor(self):
        prior=verify(self.folder)["bundle_sha256"]
        e={**self.evidence,"retrieved_utc":"2026-12-31T11:01:00Z","retrieved_myt":"2026-12-31T19:01:00+08:00"}
        self.write(e)
        self.assertTrue(verify(self.folder)["verified"])
        self.assertEqual(verify(self.folder)["source_authenticity"],"not_established")
        with self.assertRaises(ValueError): verify(self.folder,prior)

    def test_manifest_errors_clean_cli(self):
        orig=json.dumps(self.evidence)
        raws=[b'[]',b'null',b'{',b'{}',b'{"rows":0,'+orig[1:].encode(),
              b'['*1100+b']'*1100,b'{"extra":1,'+orig[1:].encode()]
        for raw in raws:
            with self.subTest(raw=raw[:40]):
                (self.folder/"evidence.json").write_bytes(raw)
                run=subprocess.run([sys.executable,str(HERE/"verify_evidence.py"),str(self.folder)],capture_output=True,text=True)
                self.assertEqual(run.returncode,2)
                self.assertFalse(run.stdout)
                self.assertNotIn("Traceback",run.stderr)

    def test_csv_malformed_even_with_matching_hash(self):
        for raw in (b"series_type,date,date\nlevel,2026-12-31,2026-12-31\n",
                    b"series_type,date\nlevel,2026-2-1\n",
                    b"series_type,date\nlevel,2026-12-31,extra\n"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                manifest(raw,self.evidence["retrieved_utc"],self.evidence["retrieved_myt"])

    def test_collector_produces_valid_bundle(self):
        response=MagicMock()
        response.return_value.__enter__.return_value.status=200
        response.return_value.__enter__.return_value.read.return_value=CSV
        with patch("collect_fuel.urlopen",response):
            folder=collect(self.folder)
        self.assertEqual(verify(folder)["rows"],2)

    def test_manifest_reordering_and_crlf(self):
        # Semantic JSON ordering and historical line endings are not authenticity.
        original=verify(self.folder)["bundle_sha256"]
        (self.folder/"evidence.json").write_text(json.dumps(dict(reversed(list(self.evidence.items())))))
        (self.folder/"REPORT.md").write_bytes(render_report(self.evidence).replace(b"\n",b"\r\n"))
        self.assertTrue(verify(self.folder)["verified"])
        with self.assertRaises(ValueError): verify(self.folder,original)


if __name__=="__main__":
    unittest.main()
