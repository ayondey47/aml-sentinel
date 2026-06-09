from src import config
from src.rules import RuleHit
from src.scoring import build_alerts


def test_single_hit_scores_weight_times_severity():
    hits = [RuleHit("structuring", "C0001", 1.0, {"txn_count": 5})]
    alerts = build_alerts(hits, sanctions_hits={})
    assert len(alerts) == 1
    a = alerts[0]
    assert a.customer_id == "C0001"
    assert a.score == round(100 * config.RULE_WEIGHTS["structuring"], 1)
    assert a.rule_ids == ["structuring"]

def test_multiple_hits_compound_but_cap_at_100():
    hits = [RuleHit(r, "C0001", 1.0, {}) for r in config.RULE_WEIGHTS]
    alerts = build_alerts(hits, sanctions_hits={})
    assert alerts[0].score == 100.0

def test_sanctions_boost_applied():
    hits = [RuleHit("round_amounts", "C0001", 0.5, {})]
    base = build_alerts(hits, {})[0].score
    boosted = build_alerts(hits, {"C0001": {"sdn_name": "X", "score": 95,
                                            "level": "match"}})[0].score
    assert boosted == min(100.0, round(base + config.SANCTIONS_BOOST, 1))

def test_sanctions_only_alert_created():
    alerts = build_alerts([], {"C0009": {"sdn_name": "X", "score": 95,
                                         "level": "match"}})
    assert len(alerts) == 1 and alerts[0].rule_ids == ["sanctions_match"]

def test_fingerprint_stable():
    hits = [RuleHit("structuring", "C0001", 1.0, {"txn_count": 5})]
    a1 = build_alerts(hits, {})[0]
    a2 = build_alerts(hits, {})[0]
    assert a1.fingerprint == a2.fingerprint
