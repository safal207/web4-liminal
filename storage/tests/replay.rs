use liminal_store::{set_append_failpoint_for_test, AppendFailpoint, Offset, Store};
use std::process::Command;
use tempfile::tempdir;
use ttm_core::{TraceQuery, TraceRecord, TraceStore};
use web4_trace_store::Web4Store;

fn row(thread: &str, id: &str, from: &str, to: &str) -> TraceRecord {
    TraceRecord {
        thread_id: thread.into(),
        transition_id: id.into(),
        ts: "2026-01-01T00:00:00Z".into(),
        from_state_ref: from.into(),
        to_state_ref: to.into(),
        admissibility: "allowed".into(),
        confidence: 0.8765432109876543,
        lane: "review".into(),
        seal: Some("opaque".into()),
        metadata: [("note".into(), "проверка".into())].into(),
    }
}

fn batch() -> Vec<TraceRecord> {
    let mut other = row("B", "1", "start", "waiting");
    other.lane = "manual".into();
    other.seal = None;
    vec![row("A", "1", "start", "review"), other, row("A", "2", "review", "done")]
}

#[test]
fn process_restart_and_retry() {
    if let Some(path) = std::env::var_os("WEB4_TEST_CHILD_DIR") {
        let mut db = Web4Store::open(path).unwrap();
        for r in batch() {
            db.append(r).unwrap();
        }
        // Exit without running destructors after the acknowledged writes.
        std::process::exit(0);
    }
    let dir = tempdir().unwrap();
    let status = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", "process_restart_and_retry"])
        .env("WEB4_TEST_CHILD_DIR", dir.path())
        .status().unwrap();
    assert!(status.success());
    let mut db = Web4Store::open(dir.path()).unwrap();
    assert_eq!(db.iter(Default::default()).cloned().collect::<Vec<_>>(), batch());
    assert_eq!(db.state_ref("A").unwrap(), Some("done"));
    assert_eq!(db.state_ref("B").unwrap(), Some("waiting"));
    for r in batch() {
        db.append(r).unwrap();
    }
    let query = TraceQuery {
        thread_id: Some("B".into()), lane: Some("manual".into()), limit: Some(1),
    };
    assert_eq!(db.iter(query).next(), Some(&batch()[1]));
    drop(db);
    let wal = Store::open(dir.path()).unwrap();
    assert_eq!(wal.stream_from(Offset::start()).unwrap().collect::<Result<Vec<_>, _>>().unwrap().len(), 3);
}

#[test]
fn lost_ack_requires_reopen_and_deduplicates() {
    let dir = tempdir().unwrap();
    let mut db = Web4Store::open(dir.path()).unwrap();
    let first = row("A", "1", "start", "review");
    set_append_failpoint_for_test(AppendFailpoint::AfterSyncBeforeAck);
    assert!(db.append(first.clone()).is_err());
    assert!(db.needs_reopen());
    assert!(db.state_ref("A").is_err());
    assert!(db.append(first.clone()).is_err());
    drop(db);
    let mut db = Web4Store::open(dir.path()).unwrap();
    assert_eq!(db.state_ref("A").unwrap(), Some("review"));
    db.append(first).unwrap();
    db.append(row("A", "2", "review", "done")).unwrap();
    drop(db);
    let db = Web4Store::open(dir.path()).unwrap();
    assert_eq!(db.iter(Default::default()).count(), 2);
    assert_eq!(db.state_ref("A").unwrap(), Some("done"));
}

#[test]
fn invalid_events_leave_history_unchanged() {
    let dir = tempdir().unwrap();
    let mut db = Web4Store::open(dir.path()).unwrap();
    db.append(row("A", "1", "start", "review")).unwrap();
    assert!(db.append(row("A", "1", "review", "done")).is_err());
    assert!(db.append(row("A", "2", "start", "done")).is_err());
    assert!(db.append(row("A", " ", "review", "done")).is_err());
    let mut invalid = row("A", "2", "review", "done");
    invalid.confidence = f64::NAN;
    assert!(db.append(invalid).is_err());
    assert!(!db.needs_reopen());
    drop(db);
    let db = Web4Store::open(dir.path()).unwrap();
    assert_eq!(db.iter(Default::default()).count(), 1);
}

#[test]
fn foreign_frames_fail_replay() {
    let dir = tempdir().unwrap();
    let mut wal = Store::open(dir.path()).unwrap();
    wal.append(b"{}").unwrap();
    drop(wal);
    assert!(Web4Store::open(dir.path()).is_err());
}
