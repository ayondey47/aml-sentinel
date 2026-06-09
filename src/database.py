"""SQLite alert/case store with audit trail."""
import json
import sqlite3
from datetime import datetime, timezone

from src import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    fingerprint TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    score REAL NOT NULL,
    rule_ids TEXT NOT NULL,
    evidence TEXT NOT NULL,
    sanctions TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS case_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL REFERENCES alerts(fingerprint),
    note TEXT NOT NULL, author TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL REFERENCES alerts(fingerprint),
    actor TEXT NOT NULL, from_status TEXT NOT NULL, to_status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

VALID_STATUSES = {"new", "in_review", "escalated", "closed_no_action"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _conn(path: str = config.DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: str = config.DB_PATH) -> None:
    with _conn(path) as c:
        c.executescript(SCHEMA)


def save_alerts(alerts, path: str = config.DB_PATH) -> None:
    """Insert new alerts; existing fingerprints keep their status/notes."""
    init_db(path)
    with _conn(path) as c:
        for a in alerts:
            c.execute(
                "INSERT INTO alerts (fingerprint, customer_id, score, rule_ids,"
                " evidence, sanctions, status, created_at)"
                " VALUES (?,?,?,?,?,?,'new',?)"
                " ON CONFLICT(fingerprint) DO UPDATE SET score=excluded.score",
                (a.fingerprint, a.customer_id, a.score, json.dumps(a.rule_ids),
                 json.dumps(a.evidence, default=str),
                 json.dumps(a.sanctions) if a.sanctions else None, _now()))


def fetch_alerts(path: str = config.DB_PATH, status: str | None = None) -> list[dict]:
    q = "SELECT * FROM alerts"
    args = []
    if status:
        q += " WHERE status = ?"
        args.append(status)
    q += " ORDER BY score DESC"
    with _conn(path) as c:
        return [dict(r) for r in c.execute(q, args)]


def fetch_alert(fingerprint: str, path: str = config.DB_PATH) -> dict | None:
    with _conn(path) as c:
        r = c.execute("SELECT * FROM alerts WHERE fingerprint = ?",
                      (fingerprint,)).fetchone()
        return dict(r) if r else None


def set_disposition(fingerprint: str, to_status: str, actor: str,
                    path: str = config.DB_PATH) -> None:
    if to_status not in VALID_STATUSES:
        raise ValueError(f"invalid status: {to_status}")
    with _conn(path) as c:
        row = c.execute("SELECT status FROM alerts WHERE fingerprint = ?",
                        (fingerprint,)).fetchone()
        if row is None:
            raise KeyError(fingerprint)
        c.execute("UPDATE alerts SET status = ? WHERE fingerprint = ?",
                  (to_status, fingerprint))
        c.execute("INSERT INTO audit_log (fingerprint, actor, from_status,"
                  " to_status, created_at) VALUES (?,?,?,?,?)",
                  (fingerprint, actor, row["status"], to_status, _now()))


def add_note(fingerprint: str, note: str, author: str,
             path: str = config.DB_PATH) -> None:
    with _conn(path) as c:
        c.execute("INSERT INTO case_notes (fingerprint, note, author,"
                  " created_at) VALUES (?,?,?,?)",
                  (fingerprint, note, author, _now()))


def fetch_notes(fingerprint: str, path: str = config.DB_PATH) -> list[dict]:
    with _conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM case_notes WHERE fingerprint = ? ORDER BY id DESC",
            (fingerprint,))]


def fetch_audit(fingerprint: str, path: str = config.DB_PATH) -> list[dict]:
    with _conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM audit_log WHERE fingerprint = ? ORDER BY id DESC",
            (fingerprint,))]
