"""Typology detection rules. Each rule: (txns_df[, customers_df]) -> list[RuleHit]."""
from dataclasses import dataclass, field

import pandas as pd

from src import config


@dataclass
class RuleHit:
    rule_id: str
    customer_id: str
    severity: float                      # 0..1
    evidence: dict = field(default_factory=dict)


def _customer_txns(txns: pd.DataFrame) -> pd.DataFrame:
    """Long view: one row per (customer, txn) with direction."""
    out_ = txns[txns["sender_id"].str.startswith("C")].copy()
    out_["customer_id"], out_["direction"] = out_["sender_id"], "debit"
    in_ = txns[txns["receiver_id"].str.startswith("C")].copy()
    in_["customer_id"], in_["direction"] = in_["receiver_id"], "credit"
    return pd.concat([out_, in_], ignore_index=True)


def rule_structuring(txns: pd.DataFrame) -> list[RuleHit]:
    cash = txns[(txns["channel"] == "cash_deposit")
                & txns["amount"].between(config.STRUCT_MIN, config.STRUCT_MAX)
                & txns["receiver_id"].str.startswith("C")]
    hits = []
    for cid, g in cash.groupby("receiver_id"):
        g = g.sort_values("timestamp")
        window = pd.Timedelta(days=config.STRUCT_WINDOW_DAYS)
        counts = g.rolling(window, on="timestamp")["amount"].count()
        if counts.max() >= config.STRUCT_MIN_COUNT:
            n = int(counts.max())
            hits.append(RuleHit("structuring", cid, min(1.0, n / 6), {
                "txn_count": len(g), "window_max": n,
                "total_usd": round(g["amount"].sum(), 2),
                "txn_ids": list(g["txn_id"])[:20]}))
    return hits


def rule_round_amounts(txns: pd.DataFrame) -> list[RuleHit]:
    ct = _customer_txns(txns)
    rounds = ct[(ct["amount"] >= config.ROUND_MIN_USD)
                & (ct["amount"] % 1000 == 0) & (ct["direction"] == "debit")]
    hits = []
    for cid, g in rounds.groupby("customer_id"):
        g = g.sort_values("timestamp")
        window = pd.Timedelta(days=config.ROUND_WINDOW_DAYS)
        counts = g.rolling(window, on="timestamp")["amount"].count()
        if counts.max() >= config.ROUND_MIN_COUNT:
            hits.append(RuleHit("round_amounts", cid, min(1.0, counts.max() / 10), {
                "txn_count": len(g), "total_usd": round(g["amount"].sum(), 2),
                "txn_ids": list(g["txn_id"])[:20]}))
    return hits


def rule_high_risk_geo(txns: pd.DataFrame) -> list[RuleHit]:
    ct = _customer_txns(txns)
    other_cty = ct["receiver_country"].where(ct["direction"] == "debit",
                                             ct["sender_country"])
    risky = ct[other_cty.isin(config.FATF_HIGH_RISK)].copy()
    risky["risk_country"] = other_cty[risky.index]
    hits = []
    for cid, g in risky.groupby("customer_id"):
        if len(g) >= config.GEO_MIN_TXNS and g["amount"].sum() >= config.GEO_MIN_USD:
            hits.append(RuleHit("high_risk_geo", cid, min(1.0, len(g) / 8), {
                "txn_count": len(g), "total_usd": round(g["amount"].sum(), 2),
                "countries": sorted(g["risk_country"].unique()),
                "txn_ids": list(g["txn_id"])[:20]}))
    return hits


def rule_rapid_layering(txns: pd.DataFrame) -> list[RuleHit]:
    hits = []
    credits = txns[txns["receiver_id"].str.startswith("C")]
    debits = txns[txns["sender_id"].str.startswith("C")]
    for cid in set(credits["receiver_id"]) & set(debits["sender_id"]):
        cin = credits[credits["receiver_id"] == cid].sort_values("timestamp")
        cout = debits[debits["sender_id"] == cid].sort_values("timestamp")
        cycles, evidence_ids, used = 0, [], set()
        for _, tin in cin.iterrows():
            lo, hi = tin["amount"] * (1 - config.LAYER_AMT_TOL), tin["amount"]
            cand = cout[(cout["timestamp"] > tin["timestamp"])
                        & (cout["timestamp"] <= tin["timestamp"]
                           + pd.Timedelta(hours=config.LAYER_WINDOW_HOURS))
                        & cout["amount"].between(lo, hi)
                        & ~cout["txn_id"].isin(used)]
            if len(cand) and tin["amount"] >= 5000:
                out_row = cand.iloc[0]
                used.add(out_row["txn_id"])
                cycles += 1
                evidence_ids += [tin["txn_id"], out_row["txn_id"]]
        if cycles >= config.LAYER_MIN_CYCLES:
            hits.append(RuleHit("rapid_layering", cid, min(1.0, cycles / 5),
                                {"cycles": cycles, "txn_ids": evidence_ids[:20]}))
    return hits


def rule_dormant_activation(txns: pd.DataFrame,
                            customers: pd.DataFrame) -> list[RuleHit]:
    ct = _customer_txns(txns)
    hits = []
    for cid, g in ct.groupby("customer_id"):
        g = g.sort_values("timestamp")
        # only gaps between transactions count as dormancy — an account that
        # simply started transacting late is not a dormant-activation case
        gaps = g["timestamp"].diff().dt.days.fillna(0)
        idle_idx = gaps[gaps >= config.DORMANT_DAYS].index
        for i in idle_idx:
            wake = g.loc[i, "timestamp"]
            burst = g[(g["timestamp"] >= wake) & (g["timestamp"] <= wake
                      + pd.Timedelta(days=config.DORMANT_BURST_DAYS))]
            if burst["amount"].sum() >= config.DORMANT_BURST_USD:
                hits.append(RuleHit("dormant_activation", cid, 0.8, {
                    "idle_days": int(gaps[i]), "burst_usd": round(burst["amount"].sum(), 2),
                    "txn_ids": list(burst["txn_id"])[:20]}))
                break
    return hits


def rule_fan_in_fan_out(txns: pd.DataFrame) -> list[RuleHit]:
    credits = txns[txns["receiver_id"].str.startswith("C")]
    debits = txns[txns["sender_id"].str.startswith("C")]
    hits = []
    for cid, g in credits.groupby("receiver_id"):
        g = g.sort_values("timestamp")
        window = pd.Timedelta(days=config.FAN_WINDOW_DAYS)
        for _, anchor in g.iloc[:: max(1, len(g) // 10)].iterrows():
            win = g[(g["timestamp"] >= anchor["timestamp"])
                    & (g["timestamp"] <= anchor["timestamp"] + window)]
            uniq = win["sender_id"].nunique()
            inflow = win["amount"].sum()
            if (uniq >= config.FAN_MIN_COUNTERPARTIES
                    and inflow >= config.FAN_MIN_INFLOW_USD):
                out_win = debits[(debits["sender_id"] == cid)
                                 & (debits["timestamp"] >= anchor["timestamp"])
                                 & (debits["timestamp"] <= anchor["timestamp"]
                                    + window + pd.Timedelta(days=14))]
                if out_win["amount"].sum() >= config.FAN_OUTFLOW_RATIO * inflow:
                    hits.append(RuleHit("fan_in_fan_out", cid,
                                        min(1.0, uniq / 15), {
                        "unique_senders": int(uniq),
                        "inflow_usd": round(inflow, 2),
                        "outflow_usd": round(out_win["amount"].sum(), 2),
                        "txn_ids": (list(win["txn_id"]) + list(out_win["txn_id"]))[:20]}))
                    break
    return hits


def run_all_rules(txns: pd.DataFrame, customers: pd.DataFrame) -> list[RuleHit]:
    hits = []
    hits += rule_structuring(txns)
    hits += rule_round_amounts(txns)
    hits += rule_high_risk_geo(txns)
    hits += rule_rapid_layering(txns)
    hits += rule_dormant_activation(txns, customers)
    hits += rule_fan_in_fan_out(txns)
    return hits
