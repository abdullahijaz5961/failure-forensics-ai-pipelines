from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from .schemas import Diagnosis, EvalCase, TraceRecord

DDL = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS traces (
    trace_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    final_score REAL NOT NULL,
    flagged INTEGER NOT NULL,
    root_cause_step TEXT,
    failure_category TEXT,
    diagnosis_confidence REAL,
    diagnosis_latency_ms REAL,
    trace_path TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS eval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    total_cases INTEGER NOT NULL,
    resolved_cases INTEGER NOT NULL,
    resolution_rate REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_traces_created ON traces(created_at);
CREATE INDEX IF NOT EXISTS idx_traces_status ON traces(status);
"""


class TraceStore:
    def __init__(self, db_path: Path, trace_dir: Path, eval_path: Path):
        self.db_path = Path(db_path)
        self.trace_dir = Path(trace_dir)
        self.eval_path = Path(eval_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        if not self.eval_path.exists():
            self.eval_path.parent.mkdir(parents=True, exist_ok=True)
            self.eval_path.write_text("[]", encoding="utf-8")
        with self.connect() as conn:
            conn.executescript(DDL)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_trace(self, trace: TraceRecord, diagnosis_latency_ms: float | None = None) -> None:
        path = self.trace_dir / f"{trace.trace_id}.json"
        path.write_text(trace.model_dump_json(indent=2), encoding="utf-8")
        diagnosis = trace.diagnosis
        with self.connect() as conn:
            conn.execute("""
                INSERT INTO traces(trace_id,created_at,status,final_score,flagged,root_cause_step,failure_category,diagnosis_confidence,diagnosis_latency_ms,trace_path)
                VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(trace_id) DO UPDATE SET
                  status=excluded.status, final_score=excluded.final_score, flagged=excluded.flagged,
                  root_cause_step=excluded.root_cause_step, failure_category=excluded.failure_category,
                  diagnosis_confidence=excluded.diagnosis_confidence, diagnosis_latency_ms=COALESCE(excluded.diagnosis_latency_ms,traces.diagnosis_latency_ms),
                  trace_path=excluded.trace_path
            """, (
                trace.trace_id, trace.created_at.isoformat(), trace.status.value, trace.final_score,
                int(trace.flagged), diagnosis.root_cause_step if diagnosis else None,
                diagnosis.failure_category.value if diagnosis else None,
                diagnosis.confidence if diagnosis else None, diagnosis_latency_ms, str(path),
            ))

    def get_trace(self, trace_id: str) -> TraceRecord | None:
        path = self.trace_dir / f"{trace_id}.json"
        if not path.exists():
            return None
        return TraceRecord.model_validate_json(path.read_text(encoding="utf-8"))

    def list_traces(self, limit: int = 100, status: str | None = None) -> list[dict]:
        query = "SELECT * FROM traces"
        params: list[Any] = []
        if status:
            query += " WHERE status=?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(query, params)]

    def append_eval_case(self, case: EvalCase) -> None:
        cases = self.load_eval_cases()
        cases.append(case)
        self.save_eval_cases(cases)

    def load_eval_cases(self) -> list[EvalCase]:
        return [EvalCase.model_validate(x) for x in json.loads(self.eval_path.read_text(encoding="utf-8"))]

    def save_eval_cases(self, cases: list[EvalCase]) -> None:
        self.eval_path.write_text(json.dumps([c.model_dump(mode="json") for c in cases], indent=2), encoding="utf-8")

    def record_eval_run(self, total: int, resolved: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO eval_runs(created_at,total_cases,resolved_cases,resolution_rate) VALUES(?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), total, resolved, resolved / total if total else 0.0),
            )

    def analytics(self) -> dict:
        with self.connect() as conn:
            totals = dict(conn.execute("""
                SELECT COUNT(*) trace_count,
                       SUM(CASE WHEN status='failure' OR status='degraded' THEN 1 ELSE 0 END) bad_trace_count,
                       SUM(flagged) flagged_count,
                       AVG(final_score) avg_final_score,
                       AVG(diagnosis_latency_ms) avg_diagnosis_latency_ms
                FROM traces
            """).fetchone())
            by_status = [dict(r) for r in conn.execute("SELECT status,COUNT(*) count FROM traces GROUP BY status")]
            by_step = [dict(r) for r in conn.execute("SELECT root_cause_step,COUNT(*) count FROM traces WHERE root_cause_step IS NOT NULL GROUP BY root_cause_step ORDER BY count DESC")]
            by_category = [dict(r) for r in conn.execute("SELECT failure_category,COUNT(*) count FROM traces WHERE failure_category IS NOT NULL GROUP BY failure_category ORDER BY count DESC")]
            trend = [dict(r) for r in conn.execute("SELECT substr(created_at,1,10) day,COUNT(*) traces,SUM(CASE WHEN status!='success' THEN 1 ELSE 0 END) bad FROM traces GROUP BY day ORDER BY day")]
            eval_runs = [dict(r) for r in conn.execute("SELECT * FROM eval_runs ORDER BY created_at")]
        count = totals.get("trace_count") or 0
        bad = totals.get("bad_trace_count") or 0
        totals["failure_rate"] = bad / count if count else 0.0
        return {"totals": totals, "by_status": by_status, "by_step": by_step, "by_category": by_category, "trend": trend, "eval_runs": eval_runs}
