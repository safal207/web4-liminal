"""Validate a complete Web4 batch before emitting a RINSE-readable JSONL view."""
import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "spec/profiles/web4-event-v0.1.schema.json"
EVENT = Draft202012Validator(
    json.loads(SCHEMA.read_text(encoding="utf-8")), format_checker=FormatChecker()
)


def load_source(name, path):
    # Load only the standalone upstream module, avoiding package-level imports.
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def project(records, validate_records):
    if not records:
        raise ValueError("empty event batch")
    views = []
    for line, row in enumerate(records, 1):
        error = next(EVENT.iter_errors(row), None)
        if error:
            raise ValueError(f"event {line}: {error.message}")
        ts = row["ts"]
        if isinstance(ts, (int, float)) and not math.isfinite(ts):
            raise ValueError(f"event {line}: invalid timestamp")
        context = dict(row.get("context", {}))
        if context.setdefault("thread_id", row["thread_id"]) != row["thread_id"]:
            raise ValueError(f"event {line}: conflicting thread_id")
        view = {**row, "context": context}
        # The pinned RINSE reader uses ts or timestamp, so 0 needs an alias.
        if ts == 0:
            view["timestamp"] = ts
        views.append(view)
    errors = validate_records(records)
    if errors:
        raise ValueError("\n".join(errors))
    return views


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--ttrace", type=Path, default=ROOT.parent / "T-Trace")
    args = parser.parse_args()
    try:
        validator = load_source("ttrace_base", args.ttrace / "ttrace/validation.py")
        with args.source.open(encoding="utf-8") as source:
            rows = [json.loads(s, object_pairs_hook=unique_object) for s in source if s.strip()]
        views = project(rows, validator.validate_records)
        output = "\n".join(json.dumps(v, allow_nan=False) for v in views)
    except (OSError, ValueError, OverflowError) as exc:
        print(f"Web4: {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
