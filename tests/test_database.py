import json

from src.database import (add_note, fetch_alert, fetch_alerts, fetch_audit,
                          fetch_notes, init_db, save_alerts, set_disposition)
from src.rules import RuleHit
from src.scoring import build_alerts


def _alerts():
    hits = [RuleHit("structuring", "C0001", 1.0, {"txn_count": 5}),
            RuleHit("round_amounts", "C0002", 0.6, {"txn_count": 6})]
    return build_alerts(hits, {})

def _db(tmp_path):
    p = str(tmp_path / "t.db")
    init_db(p)
    return p


def test_save_and_fetch(tmp_path):
    p = _db(tmp_path)
    save_alerts(_alerts(), p)
    rows = fetch_alerts(p)
    assert len(rows) == 2 and rows[0]["score"] >= rows[1]["score"]
    assert rows[0]["status"] == "new"

def test_idempotent_save_preserves_disposition(tmp_path):
    p = _db(tmp_path)
    save_alerts(_alerts(), p)
    fp = fetch_alerts(p)[0]["fingerprint"]
    set_disposition(fp, "escalated", "analyst", p)
    save_alerts(_alerts(), p)  # pipeline re-run
    assert fetch_alert(fp, p)["status"] == "escalated"
    assert len(fetch_alerts(p)) == 2  # no duplicates

def test_disposition_writes_audit(tmp_path):
    p = _db(tmp_path)
    save_alerts(_alerts(), p)
    fp = fetch_alerts(p)[0]["fingerprint"]
    set_disposition(fp, "closed_no_action", "analyst", p)
    audit = fetch_audit(fp, p)
    assert audit and audit[0]["from_status"] == "new"
    assert audit[0]["to_status"] == "closed_no_action"

def test_notes(tmp_path):
    p = _db(tmp_path)
    save_alerts(_alerts(), p)
    fp = fetch_alerts(p)[0]["fingerprint"]
    add_note(fp, "checked KYC file", "analyst", p)
    assert fetch_notes(fp, p)[0]["note"] == "checked KYC file"

def test_evidence_round_trips_json(tmp_path):
    p = _db(tmp_path)
    save_alerts(_alerts(), p)
    row = fetch_alerts(p)[0]
    assert json.loads(row["evidence"])
