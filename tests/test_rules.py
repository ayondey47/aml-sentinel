import pandas as pd

from src.rules import (RuleHit, rule_dormant_activation, rule_fan_in_fan_out,
                       rule_high_risk_geo, rule_rapid_layering,
                       rule_round_amounts, rule_structuring, run_all_rules)

TS = pd.Timestamp("2025-07-01")

_counter = [0]

def _row(ts, sender, receiver, amount, channel="wire", r_cty="US", s_cty="US"):
    _counter[0] += 1
    return {"txn_id": f"T{_counter[0]:04d}", "timestamp": ts, "sender_id": sender,
            "receiver_id": receiver, "amount": amount, "channel": channel,
            "sender_country": s_cty, "receiver_country": r_cty}

def _txns(rows):
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def test_structuring_fires_on_repeated_subthreshold_cash():
    rows = [_row(TS + pd.Timedelta(days=i), "CASH", "C0001", 9200,
                 channel="cash_deposit") for i in range(4)]
    hits = rule_structuring(_txns(rows))
    assert len(hits) == 1 and hits[0].customer_id == "C0001"
    assert hits[0].rule_id == "structuring"
    assert hits[0].evidence["txn_count"] == 4

def test_structuring_ignores_normal_deposits():
    rows = [_row(TS + pd.Timedelta(days=i), "CASH", "C0001", 500,
                 channel="cash_deposit") for i in range(4)]
    assert rule_structuring(_txns(rows)) == []

def test_round_amounts_fires():
    rows = [_row(TS + pd.Timedelta(days=i), "C0002", "EXT00001", 5000.0)
            for i in range(6)]
    hits = rule_round_amounts(_txns(rows))
    assert len(hits) == 1 and hits[0].customer_id == "C0002"

def test_round_amounts_ignores_odd_values():
    rows = [_row(TS + pd.Timedelta(days=i), "C0002", "EXT00001", 5013.27)
            for i in range(6)]
    assert rule_round_amounts(_txns(rows)) == []

def test_high_risk_geo_fires():
    rows = [_row(TS + pd.Timedelta(days=i), "C0003", "EXT00002", 6000,
                 r_cty="IR") for i in range(3)]
    hits = rule_high_risk_geo(_txns(rows))
    assert len(hits) == 1 and "IR" in hits[0].evidence["countries"]

def test_high_risk_geo_needs_volume():
    rows = [_row(TS, "C0003", "EXT00002", 100, r_cty="IR")]
    assert rule_high_risk_geo(_txns(rows)) == []

def test_rapid_layering_fires_on_pass_through():
    rows = []
    for i in range(3):
        t = TS + pd.Timedelta(days=10 * i)
        rows.append(_row(t, "EXT03001", "C0010", 20000))
        rows.append(_row(t + pd.Timedelta(hours=12), "C0010", "EXT03501", 19000))
    hits = rule_rapid_layering(_txns(rows))
    assert len(hits) == 1 and hits[0].evidence["cycles"] >= 3

def test_rapid_layering_ignores_slow_money():
    rows = [_row(TS, "EXT03001", "C0010", 20000),
            _row(TS + pd.Timedelta(days=30), "C0010", "EXT03501", 19000)]
    assert rule_rapid_layering(_txns(rows)) == []

def test_dormant_activation_fires():
    customers = pd.DataFrame([{"customer_id": "C0020",
                               "opened_date": "2023-01-01"}])
    rows = [_row(pd.Timestamp("2025-05-01"), "EXT05000", "C0020", 150)]
    rows += [_row(pd.Timestamp("2026-04-01") + pd.Timedelta(days=i),
                  "EXT05001", "C0020", 6000) for i in range(4)]
    hits = rule_dormant_activation(_txns(rows), customers)
    assert len(hits) == 1 and hits[0].rule_id == "dormant_activation"

def test_dormant_activation_ignores_active_accounts():
    customers = pd.DataFrame([{"customer_id": "C0020",
                               "opened_date": "2023-01-01"}])
    rows = [_row(TS + pd.Timedelta(days=30 * i), "EXT05001", "C0020", 200)
            for i in range(10)]
    assert rule_dormant_activation(_txns(rows), customers) == []

def test_fan_in_fan_out_fires():
    rows = [_row(TS + pd.Timedelta(days=i), f"EXT0400{i}", "C0030", 2000)
            for i in range(9)]
    rows.append(_row(TS + pd.Timedelta(days=10), "C0030", "EXT04500", 15000))
    hits = rule_fan_in_fan_out(_txns(rows))
    assert len(hits) == 1 and hits[0].evidence["unique_senders"] >= 8

def test_run_all_rules_aggregates():
    rows = [_row(TS + pd.Timedelta(days=i), "CASH", "C0001", 9200,
                 channel="cash_deposit") for i in range(4)]
    customers = pd.DataFrame([{"customer_id": "C0001", "opened_date": "2024-01-01"}])
    hits = run_all_rules(_txns(rows), customers)
    assert any(h.rule_id == "structuring" for h in hits)
