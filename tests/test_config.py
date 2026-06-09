from src import config

def test_rule_weights_cover_all_rules():
    assert set(config.RULE_WEIGHTS) == {
        "structuring", "rapid_layering", "fan_in_fan_out",
        "high_risk_geo", "dormant_activation", "round_amounts",
    }
    assert all(0 < w <= 1 for w in config.RULE_WEIGHTS.values())
