from src.rules import RuleHit
from src.sar import draft_narrative
from src.scoring import build_alerts

CUSTOMER = {"customer_id": "C0001", "name": "John Smith", "country": "US",
            "opened_date": "2024-01-15", "segment": "retail"}


def _alert():
    hits = [RuleHit("structuring", "C0001", 1.0,
                    {"txn_count": 5, "total_usd": 46000.0,
                     "window_max": 5, "txn_ids": ["T1", "T2"]})]
    return build_alerts(hits, {})[0]


def test_narrative_contains_key_facts():
    text = draft_narrative(_alert(), CUSTOMER)
    assert "John Smith" in text
    assert "structuring" in text.lower() or "reporting threshold" in text
    assert "$46,000.00" in text
    assert "C0001" in text

def test_narrative_deterministic():
    assert draft_narrative(_alert(), CUSTOMER) == draft_narrative(_alert(), CUSTOMER)

def test_narrative_mentions_sanctions_when_present():
    a = _alert()
    a.sanctions = {"sdn_name": "SMITH, John", "score": 93.0, "level": "match"}
    assert "OFAC" in draft_narrative(a, CUSTOMER)
