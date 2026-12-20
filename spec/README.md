# Spec Roadmap

This directory hosts **normative** protocol specifications for the Web4 Liminal Care Stack.

Current status: incubation.

## Planned Spec Surface

- `capu.md` - Causal Processing Unit normative behavior
- `cml.md` - Causal Memory Layer normative structure
- `lpt.md` - Liminal Passage constraints and transition semantics
- `t-trace.md` - Irreversible transition trace format/invariants
- `rinse.md` - Reflective integration model

## Versioning Policy

- `v0.x` - exploratory, backward compatibility not guaranteed
- `v1.0` - stable normative baseline
- all breaking changes require explicit migration notes

## Conformance Model

Each spec should define:

1. required fields and structures
2. mandatory invariants
3. invalid-state examples
4. reference validation procedure
5. minimal canonical fixtures
## WEB4-001 and WEB4-002 · Event profile v0.1

[Event schema](profiles/web4-event-v0.1.schema.json) · [Two-thread example](../tests/fixtures/web4.jsonl)

This opt-in profile lets a T-Trace batch reach the RINSE JSONL reader with
its thread identity, text and zero-valued timestamps intact. Existing
T-Trace streams remain valid under their original contract.

* Each nonblank JSONL line MUST be a JSON object with unique keys, nonblank
  id, thread_id and text, a type of sense, transition or commit, and ts as
  finite Unix seconds or a timezone-qualified date-time (see schema).
* The batch MUST contain at least one event. The pinned T-Trace validator
  enforces unique IDs across threads and nondecreasing timestamps within
  each thread. A transition needs an earlier sense or transition in its
  thread. A commit needs an earlier transition in that thread.
* The input reserves kind, timestamp and context.ttrace_line for adapters.
  context.thread_id, if supplied, MUST equal thread_id. The bridge copies
  thread_id into context and adds timestamp for numeric zero in the view.
  The original remains unchanged. RINSE maps type to kind and supplies the
  line number. Keep the source for extension fields outside the reader's view.
* A batch with only {"id":"a","thread_id":"A","type":"commit","ts":0,"text":"Done"}
  is invalid because the transition is missing. Invalid batches emit no rows.
* Migration requires an explicit text field from the producer. Move reserved
  aliases out of the input before conversion. The output is a derived view
  for the RINSE reader. Never redirect it over the source. This in-memory
  batch check does not verify authorization or run the RINSE reflection engine.

### Reproduce from the Web4 checkout (Python 3.11+)

Use trusted sibling checkouts as below. The bridge loads Python code from
the T-Trace checkout. CI pins the same two modules under .upstream.

```sh
git clone https://github.com/safal207/T-Trace.git ../T-Trace
git -C ../T-Trace checkout --detach ff18464b9db6453c5884388272080d8aabe551b4
git clone https://github.com/safal207/rinse.git ../rinse
git -C ../rinse checkout --detach 3be0d2ceb1440641b141cdb80c82ed118e4186dd
python -m pip install 'jsonschema[format-nongpl]==4.26.0' pytest
python -m pytest -q tests
python scripts/web4_bridge.py tests/fixtures/web4.jsonl > rinse-view.jsonl
```
