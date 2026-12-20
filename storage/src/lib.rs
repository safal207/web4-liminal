//! Single-writer TTM trace store backed by a dedicated LiminalDB WAL.
use liminal_store::{Offset, Store};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::Path;
use ttm_core::{TraceQuery, TraceRecord, TraceStore};

#[derive(Serialize, Deserialize)]
#[serde(remote = "TraceRecord", deny_unknown_fields)]
struct WireRecord {
    thread_id: String,
    transition_id: String,
    ts: String,
    from_state_ref: String,
    to_state_ref: String,
    admissibility: String,
    confidence: f64,
    lane: String,
    seal: Option<String>,
    metadata: HashMap<String, String>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
enum Frame {
    Web4TraceV1(#[serde(with = "WireRecord")] TraceRecord),
}

#[derive(Default)]
struct History {
    rows: Vec<TraceRecord>,
    ids: HashMap<(String, String), usize>,
    tips: HashMap<String, usize>,
}

impl History {
    fn is_new(&self, row: &TraceRecord) -> Result<bool, String> {
        let fields = [
            &row.thread_id, &row.transition_id, &row.ts, &row.from_state_ref,
            &row.to_state_ref, &row.admissibility, &row.lane,
        ];
        if fields.iter().any(|s| s.trim().is_empty()) || !(0.0..=1.0).contains(&row.confidence) {
            return Err("invalid TTM fields or confidence".into());
        }
        let key = (row.thread_id.clone(), row.transition_id.clone());
        // Check retries before continuity: an old event can precede the tip.
        if let Some(&index) = self.ids.get(&key) {
            return if self.rows[index] == *row {
                Ok(false)
            } else {
                Err("conflicting transition identity".into())
            };
        }
        if let Some(&index) = self.tips.get(&row.thread_id) {
            if self.rows[index].to_state_ref != row.from_state_ref {
                return Err("discontinuous state reference".into());
            }
        }
        Ok(true)
    }

    fn push(&mut self, row: TraceRecord) {
        let index = self.rows.len();
        self.ids.insert((row.thread_id.clone(), row.transition_id.clone()), index);
        self.tips.insert(row.thread_id.clone(), index);
        self.rows.push(row);
    }
}

pub struct Web4Store {
    wal: Store,
    history: History,
    uncertain: bool,
}

impl Web4Store {
    pub fn open(path: impl AsRef<Path>) -> Result<Self, String> {
        let wal = Store::open(path).map_err(|e| e.to_string())?;
        let mut history = History::default();
        for entry in wal.stream_from(Offset::start()).map_err(|e| e.to_string())? {
            let bytes = entry.map_err(|e| e.to_string())?;
            let Frame::Web4TraceV1(row) =
                serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
            if !history.is_new(&row)? {
                return Err("duplicate frame during replay".into());
            }
            history.push(row);
        }
        Ok(Self { wal, history, uncertain: false })
    }

    pub fn needs_reopen(&self) -> bool {
        self.uncertain
    }

    pub fn state_ref(&self, thread: &str) -> Result<Option<&str>, String> {
        if self.uncertain {
            return Err("reopen after uncertain append".into());
        }
        Ok(self.history.tips.get(thread).map(|&i| self.history.rows[i].to_state_ref.as_str()))
    }
}

impl TraceStore for Web4Store {
    fn append(&mut self, row: TraceRecord) -> Result<(), String> {
        if self.uncertain {
            return Err("reopen after uncertain append".into());
        }
        if !self.history.is_new(&row)? {
            return Ok(());
        }
        let bytes = serde_json::to_vec(&Frame::Web4TraceV1(row.clone()))
            .map_err(|e| e.to_string())?;
        if let Err(e) = self.wal.append(&bytes) {
            self.uncertain = true;
            return Err(format!("uncertain append, reopen required: {e}"));
        }
        self.history.push(row);
        Ok(())
    }

    /// Acknowledged prefix only. Check needs_reopen before relying on freshness.
    fn iter(&self, query: TraceQuery) -> Box<dyn Iterator<Item = &TraceRecord> + '_> {
        let TraceQuery { thread_id, lane, limit } = query;
        Box::new(self.history.rows.iter().filter(move |r| {
            thread_id.as_ref().map_or(true, |s| s == &r.thread_id)
                && lane.as_ref().map_or(true, |s| s == &r.lane)
        }).take(limit.unwrap_or(usize::MAX)))
    }
}
