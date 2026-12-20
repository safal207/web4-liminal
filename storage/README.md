# WEB4-003 · TTM history on LiminalDB

The Rust adapter implements ttm_core::TraceStore using liminal_store::Store.
Use a dedicated empty directory for each store. Never point it at another
LiminalDB dataset. Both upstream revisions are pinned in Cargo.toml.

Run from the Web4 checkout with stable Rust and network access for Cargo.

```sh
cargo test --manifest-path storage/Cargo.toml --all-targets
```

Open Web4Store::open(path), import ttm_core::TraceStore and append TTM
TraceRecord values. On open, each Web4TraceV1 WAL frame is replayed in
append order to rebuild the history, identity index and per-thread state_ref.
The first state is unconstrained. Each later from_state_ref must match the
previous to_state_ref for that thread, across lanes. Timestamps are opaque
nonblank TTM strings. Seals and admissibility are preserved without verification.

An identical (thread_id, transition_id) retry succeeds without another write.
A changed record with that key fails. A WAL append error makes the outcome
uncertain. Drop and reopen before retrying. Until then needs_reopen is true,
state_ref fails and iter exposes only the previously acknowledged prefix.

The tests cover a separate writer process exiting without destructors, two
threads, repeated import, a lost acknowledgement after sync, rejection of
conflicts and a foreign WAL frame. This is a single-writer, full-memory
projection with per-record durability. It has no snapshot, multi-record
transaction, power-loss guarantee or automatic conversion from the Web4
event profile. A TTM transition requires explicit state references.
