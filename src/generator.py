"""Seeded synthetic transaction generator with labeled AML typologies."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

FIRST = ["James", "Maria", "Wei", "Aisha", "Carlos", "Anna", "Omar", "Priya",
         "Ivan", "Fatima", "John", "Elena", "Ahmed", "Li", "Sofia", "David",
         "Yuki", "Lucas", "Nadia", "Pedro"]
LAST = ["Smith", "Garcia", "Chen", "Khan", "Lopez", "Mueller", "Hassan",
        "Patel", "Petrov", "Ali", "Brown", "Rossi", "Nakamura", "Okafor",
        "Silva", "Johnson", "Kim", "Novak", "Diaz", "Wang"]
COUNTRIES = ["US"] * 60 + ["CA", "GB", "DE", "FR", "MX", "IN", "NG", "AE",
                           "SG", "BR"] * 3 + ["IR", "KP", "SY", "MM", "AF"]
CHANNELS = ["wire", "ach", "transfer", "cash_deposit"]
CHANNEL_P = [0.30, 0.40, 0.25, 0.05]

SIM_START = pd.Timestamp(config.SIM_START)
SIM_END = pd.Timestamp(config.SIM_END)
SIM_DAYS = (SIM_END - SIM_START).days


def _rand_ts(rng, day_lo=0, day_hi=None):
    day = int(rng.integers(day_lo, day_hi if day_hi is not None else SIM_DAYS))
    sec = int(rng.integers(0, 86400))
    return SIM_START + pd.Timedelta(days=day, seconds=sec)


def _make_customers(rng):
    rows = []
    for i in range(config.N_CUSTOMERS):
        name = f"{FIRST[rng.integers(len(FIRST))]} {LAST[rng.integers(len(LAST))]}"
        rows.append({
            "customer_id": f"C{i:04d}",
            "name": name,
            "country": COUNTRIES[rng.integers(len(COUNTRIES))],
            "opened_date": str((SIM_START - pd.Timedelta(days=int(rng.integers(30, 2000)))).date()),
            "segment": "business" if rng.random() < 0.2 else "retail",
        })
    df = pd.DataFrame(rows)
    # overwrite a few names with SDN near-misses (sanctions screening targets)
    for j, sdn_name in enumerate(config.SDN_SEED_NAMES):
        df.loc[10 + j, "name"] = sdn_name
    return df


def _txn(ts, sender, receiver, amount, channel, s_cty="US", r_cty="US"):
    return {"timestamp": ts, "sender_id": sender, "receiver_id": receiver,
            "amount": round(float(amount), 2), "channel": channel,
            "sender_country": s_cty, "receiver_country": r_cty}


def _make_normal_txns(rng, customers, skip_ids):
    txns = []
    for _, c in customers.iterrows():
        if c["customer_id"] in skip_ids:
            continue
        n = max(int(rng.poisson(8 if c["segment"] == "retail" else 25)), 2) * 6
        for _ in range(n):
            amt = float(np.exp(rng.normal(5.5, 1.1)))  # ~$60-2000 typical
            ch = CHANNELS[rng.choice(len(CHANNELS), p=CHANNEL_P)]
            other = f"EXT{int(rng.integers(0, 3000)):05d}"
            if rng.random() < 0.5:
                txns.append(_txn(_rand_ts(rng), c["customer_id"], other, amt, ch))
            else:
                txns.append(_txn(_rand_ts(rng), other, c["customer_id"], amt, ch))
    return txns


def _plant_structuring(rng, ids, truth, txns):
    for cid in ids:
        start = int(rng.integers(0, SIM_DAYS - 10))
        for _ in range(int(rng.integers(4, 8))):
            ts = _rand_ts(rng, start, start + config.STRUCT_WINDOW_DAYS)
            amt = rng.uniform(config.STRUCT_MIN, config.STRUCT_MAX - 50)
            txns.append(_txn(ts, "CASH", cid, amt, "cash_deposit"))
        truth.append({"customer_id": cid, "typology": "structuring"})


def _plant_layering(rng, ids, truth, txns):
    for cid in ids:
        for _ in range(int(rng.integers(3, 6))):
            day = int(rng.integers(0, SIM_DAYS - 3))
            amt = rng.uniform(15000, 60000)
            t_in = _rand_ts(rng, day, day + 1)
            txns.append(_txn(t_in, f"EXT{int(rng.integers(3000, 3500)):05d}", cid, amt, "wire"))
            t_out = t_in + pd.Timedelta(hours=float(rng.uniform(2, 40)))
            txns.append(_txn(t_out, cid, f"EXT{int(rng.integers(3500, 4000)):05d}",
                             amt * rng.uniform(0.9, 0.99), "wire"))
        truth.append({"customer_id": cid, "typology": "rapid_layering"})


def _plant_mule_rings(rng, ring_groups, truth, txns):
    ext_seq = [4000]
    for members in ring_groups:
        hub, spokes = members[0], members[1:]
        start = int(rng.integers(0, SIM_DAYS - 40))
        for sp in spokes:
            # each mule collects from 9-14 distinct victim senders
            collected = 0.0
            for _ in range(int(rng.integers(9, 15))):
                amt = rng.uniform(500, 3000)
                collected += amt
                txns.append(_txn(_rand_ts(rng, start, start + 20),
                                 f"EXT{ext_seq[0]:05d}", sp, amt, "transfer"))
                ext_seq[0] += 1
            txns.append(_txn(_rand_ts(rng, start + 20, start + 25), sp, hub,
                             collected * 0.9, "transfer"))
        txns.append(_txn(_rand_ts(rng, start + 25, start + 30), hub,
                         f"EXT{int(rng.integers(4500, 4600)):05d}",
                         rng.uniform(20000, 60000), "wire", "US", "AE"))
        for m in members:
            truth.append({"customer_id": m, "typology": "fan_in_fan_out"})


def _plant_dormant(rng, ids, truth, txns):
    for cid in ids:
        # genuine early activity, then a long quiet period, then a burst
        for _ in range(3):
            txns.append(_txn(_rand_ts(rng, 0, 60), cid,
                             f"EXT{int(rng.integers(0, 3000)):05d}",
                             rng.uniform(50, 400), "ach"))
        burst_start = SIM_DAYS - int(rng.integers(40, 80))
        for _ in range(int(rng.integers(4, 8))):
            txns.append(_txn(_rand_ts(rng, burst_start, burst_start + config.DORMANT_BURST_DAYS),
                             f"EXT{int(rng.integers(5000, 5200)):05d}", cid,
                             rng.uniform(5000, 15000), "wire"))
        truth.append({"customer_id": cid, "typology": "dormant_activation"})


def _plant_geo(rng, ids, truth, txns):
    risky = sorted(config.FATF_HIGH_RISK)
    for cid in ids:
        for _ in range(int(rng.integers(4, 8))):
            cty = risky[int(rng.integers(len(risky)))]
            txns.append(_txn(_rand_ts(rng), cid, f"EXT{int(rng.integers(5200, 5400)):05d}",
                             rng.uniform(3000, 20000), "wire", "US", cty))
        truth.append({"customer_id": cid, "typology": "high_risk_geo"})


def _plant_round(rng, ids, truth, txns):
    for cid in ids:
        start = int(rng.integers(0, SIM_DAYS - 35))
        for _ in range(int(rng.integers(config.ROUND_MIN_COUNT + 1, 10))):
            amt = float(rng.integers(2, 20)) * 1000.0
            txns.append(_txn(_rand_ts(rng, start, start + config.ROUND_WINDOW_DAYS),
                             cid, f"EXT{int(rng.integers(5400, 5600)):05d}", amt, "transfer"))
        truth.append({"customer_id": cid, "typology": "round_amounts"})


def generate(seed: int = config.SEED):
    rng = np.random.default_rng(seed)
    customers = _make_customers(rng)
    ids = list(customers["customer_id"])
    rng.shuffle(ids)
    # disjoint slices for planted typologies
    struct_ids, layer_ids = ids[0:12], ids[12:22]
    ring_groups = [ids[22:29], ids[29:36], ids[36:43]]      # 3 rings x 7 members
    dormant_ids, geo_ids, round_ids = ids[43:51], ids[51:61], ids[61:71]
    planted = set(ids[0:71])

    truth, txns = [], []
    txns.extend(_make_normal_txns(rng, customers, skip_ids=planted))
    # planted customers still get light normal traffic (except dormant ones)
    light = customers[customers["customer_id"].isin(planted - set(dormant_ids))]
    for _, c in light.iterrows():
        for _ in range(6):
            txns.append(_txn(_rand_ts(rng), c["customer_id"],
                             f"EXT{int(rng.integers(0, 3000)):05d}",
                             float(np.exp(rng.normal(5.0, 0.8))), "ach"))
    _plant_structuring(rng, struct_ids, truth, txns)
    _plant_layering(rng, layer_ids, truth, txns)
    _plant_mule_rings(rng, ring_groups, truth, txns)
    _plant_dormant(rng, dormant_ids, truth, txns)
    _plant_geo(rng, geo_ids, truth, txns)
    _plant_round(rng, round_ids, truth, txns)

    txns_df = pd.DataFrame(txns).sort_values("timestamp").reset_index(drop=True)
    txns_df.insert(0, "txn_id", [f"T{i:06d}" for i in range(len(txns_df))])
    return customers, txns_df, pd.DataFrame(truth)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.SEED)
    args = ap.parse_args()
    out = Path(config.GENERATED_DIR)
    out.mkdir(parents=True, exist_ok=True)
    customers, txns, truth = generate(args.seed)
    customers.to_csv(out / "customers.csv", index=False)
    txns.to_csv(out / "transactions.csv", index=False)
    truth.to_csv(out / "ground_truth.csv", index=False)
    print(f"wrote {len(txns)} txns, {len(customers)} customers, {len(truth)} truth labels")


if __name__ == "__main__":
    main()
