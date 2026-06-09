import pandas as pd

from src.generator import generate


def _gen():
    return generate(seed=7)

def test_deterministic():
    c1, t1, g1 = generate(seed=7)
    c2, t2, g2 = generate(seed=7)
    pd.testing.assert_frame_equal(t1, t2)
    pd.testing.assert_frame_equal(c1, c2)

def test_shapes_and_columns():
    customers, txns, truth = _gen()
    assert len(customers) == 500
    assert len(txns) > 20000
    assert set(txns.columns) >= {"txn_id", "timestamp", "sender_id",
        "receiver_id", "amount", "channel", "sender_country", "receiver_country"}
    assert set(truth.columns) == {"customer_id", "typology"}

def test_all_typologies_planted():
    _, _, truth = _gen()
    assert set(truth["typology"]) == {
        "structuring", "rapid_layering", "fan_in_fan_out",
        "high_risk_geo", "dormant_activation", "round_amounts",
    }

def test_planted_customers_disjoint_across_typologies():
    _, _, truth = _gen()
    assert truth["customer_id"].is_unique

def test_sdn_seed_names_present():
    customers, _, _ = _gen()
    from src import config
    hits = [n for n in config.SDN_SEED_NAMES
            if customers["name"].str.contains(n.split()[-1], case=False).any()]
    assert len(hits) >= 3
