import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.web4_bridge import EVENT, ROOT, load_source, project

UPSTREAM = Path(os.environ.get("WEB4_UPSTREAM", ROOT.parent))
validate = load_source("ttrace_base", UPSTREAM / "T-Trace/ttrace/validation.py").validate_records
Reader = load_source("rinse_reader", UPSTREAM / "rinse/rinse/adapters/ttrace_jsonl.py").TTraceJsonLinesSource
FIXTURE = ROOT / "tests/fixtures/web4.jsonl"


class Web4Tests(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(s) for s in FIXTURE.read_text(encoding="utf-8").splitlines()]

    def cli(self, path):
        return subprocess.run(
            [sys.executable, ROOT / "scripts/web4_bridge.py", path,
             "--ttrace", UPSTREAM / "T-Trace"],
            text=True, capture_output=True, check=False,
        )

    def test_interleaved_threads_through_both_readers(self):
        EVENT.check_schema(EVENT.schema)
        result = self.cli(FIXTURE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(validate([json.loads(s) for s in result.stdout.splitlines()]), [])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "view.jsonl"
            path.write_text(result.stdout, encoding="utf-8")
            traces = list(Reader(path).read_traces())
        self.assertEqual(len(traces), 6)
        for i, (row, trace) in enumerate(zip(self.rows, traces, strict=True), 1):
            self.assertEqual(trace, dict(
                id=row["id"], kind=row["type"], ts=row["ts"], text=row["text"],
                actor=row.get("actor"), context={
                    **row.get("context", {}), "thread_id": row["thread_id"], "ttrace_line": i,
                },
            ))

    def test_no_mutation(self):
        original = copy.deepcopy(self.rows)
        project(self.rows, validate)
        self.assertEqual(original, self.rows)

    def test_reject_bad_fields(self):
        for patch in ({"ts": True}, {"ts": float("inf")}, {"ts": "yesterday"},
                      {"text": " "}, {"thread_id": ""}, {"context": []},
                      {"context": {"thread_id": "B"}}, {"context": {"ttrace_line": 9}},
                      {"kind": "commit"}, {"timestamp": 1}, {"type": "other"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                project([{**self.rows[0], **patch}], validate)
        for key in EVENT.schema["required"]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                project([{k: v for k, v in self.rows[0].items() if k != key}], validate)

    def test_sequence_errors(self):
        a, b, step, _, end_b, end_a = self.rows
        for rows in ([], [a, a], [step], [a, end_a], [a, b, step, end_b],
                     [a, step, {**end_a, "ts": 0}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                project(rows, validate)

    def test_invalid_tail_emits_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            for tail in ('{', '{"id":"x","id":"y"}', json.dumps(self.rows[0])):
                path.write_text(FIXTURE.read_text(encoding="utf-8") + tail, encoding="utf-8")
                result = self.cli(path)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Web4:", result.stderr)
