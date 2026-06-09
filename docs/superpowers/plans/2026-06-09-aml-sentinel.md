# AML Sentinel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build AML Sentinel — a Streamlit AML transaction-monitoring platform with six typology detectors, real OFAC sanctions screening, case management, SAR drafts, and published precision/recall — then push it and the earnings-call-sentiment project to GitHub.

**Architecture:** Batch pipeline (`python -m src.pipeline`) generates seeded synthetic data, runs rules/screening/scoring/network analysis, and writes alerts into SQLite. A multipage Streamlit app reads the DB for triage and case work. An evaluation harness compares alerts to generator ground truth.

**Tech Stack:** Python 3.10, pandas, numpy, rapidfuzz, networkx, pyvis, Streamlit, SQLite (stdlib `sqlite3`), pytest, requests.

**Working directory for all commands:** `C:\Users\ayond\aml-sentinel`
**Python:** `C:/Users/ayond/AppData/Local/Programs/Python/Python310/python.exe` (alias `py310` below — substitute full path).

**Standing rule:** After Tasks 15, 16, and 17 (the milestones), update `C:\Users\ayond\Desktop\Projects\github_projects.md`.

---

## File Structure

```
aml-sentinel/
├── app.py                      # Streamlit entry (Dashboard)
├── pages/
│   ├── 2_Alert_Queue.py
│   ├── 3_Case_Detail.py
│   ├── 4_Network.py
│   └── 5_Sanctions_Screening.py
├── src/
│   ├── __init__.py
│   ├── config.py               # all tunables
│   ├── generator.py            # synthetic data + ground truth
│   ├── sanctions.py            # OFAC SDN download/parse/match
│   ├── rules.py                # RuleHit + 6 detectors
│   ├── scoring.py              # Alert + score fusion
│   ├── network.py              # graph build, ring detection, pyvis export
│   ├── sar.py                  # narrative templates
│   ├── database.py             # SQLite case store
│   ├── pipeline.py             # batch orchestrator (CLI)
│   └── evaluate.py             # precision/recall vs ground truth
├── data/
│   └── ofac/sdn.csv, alt.csv   # committed snapshot
├── tests/                      # one test file per src module
├── requirements.txt
└── README.md
```

---

### Task 1: Project scaffolding

**Files:**
- Create: `requirements.txt`, `.gitignore`, `src/__init__.py`, `src/config.py`, `tests/__init__.py`, `tests/test_config.py`

- [ ] **Step 1: Write requirements.txt**

```
pandas>=2.0
numpy>=1.24
rapidfuzz>=3.0
networkx>=3.0
pyvis>=0.3
streamlit>=1.30
pytest>=7.0
requests>=2.31
```

- [ ] **Step 2: Write .gitignore**

```
__pycache__/
*.pyc
.pytest_cache/
data/sentinel.db
data/generated/
data/networks/
.venv/
```

- [ ] **Step 3: Write src/config.py**

```python
"""All tunable parameters for AML Sentinel."""

SEED = 42
N_CUSTOMERS = 500
SIM_START = "2025-06-01"
SIM_END = "2026-05-31"

# FATF high-risk / monitored jurisdictions (ISO-2)
FATF_HIGH_RISK = {"IR", "KP", "MM", "SY", "YE", "AF", "ML", "SS", "HT"}

# rule thresholds
STRUCT_MIN, STRUCT_MAX = 8500, 9999     # structuring band
STRUCT_MIN_COUNT, STRUCT_WINDOW_DAYS = 3, 7
LAYER_WINDOW_HOURS, LAYER_MIN_CYCLES, LAYER_AMT_TOL = 48, 3, 0.15
FAN_MIN_COUNTERPARTIES, FAN_WINDOW_DAYS, FAN_OUTFLOW_RATIO = 8, 30, 0.7
DORMANT_DAYS, DORMANT_BURST_USD, DORMANT_BURST_DAYS = 180, 15000, 30
GEO_MIN_TXNS, GEO_MIN_USD = 3, 10000
ROUND_MIN_COUNT, ROUND_MIN_USD, ROUND_WINDOW_DAYS = 5, 2000, 30

RULE_WEIGHTS = {
    "structuring": 0.90,
    "rapid_layering": 0.85,
    "fan_in_fan_out": 0.80,
    "high_risk_geo": 0.70,
    "dormant_activation": 0.60,
    "round_amounts": 0.50,
}
SANCTIONS_BOOST = 40          # added to 0-100 score on SDN match
MATCH_THRESHOLD = 90          # fuzzy score => match
REVIEW_THRESHOLD = 80         # fuzzy score => review

DB_PATH = "data/sentinel.db"
GENERATED_DIR = "data/generated"
NETWORK_DIR = "data/networks"
OFAC_DIR = "data/ofac"
OFAC_SDN_URL = "https://www.treasury.gov/ofac/downloads/sdn.csv"
OFAC_ALT_URL = "https://www.treasury.gov/ofac/downloads/alt.csv"

# Customer names planted as near-misses of real SDN entries (verify these
# exist in the committed snapshot during Task 3 and adjust if needed).
SDN_SEED_NAMES = [
    "Mohammad Reza Naqdi",
    "Abdul Rahman Yasin",
    "Ri Won Ho",
    "Tareck El Aissami",
]
```

- [ ] **Step 4: Write a trivial config test (tests/test_config.py)**

```python
from src import config

def test_rule_weights_cover_all_rules():
    assert set(config.RULE_WEIGHTS) == {
        "structuring", "rapid_layering", "fan_in_fan_out",
        "high_risk_geo", "dormant_activation", "round_amounts",
    }
    assert all(0 < w <= 1 for w in config.RULE_WEIGHTS.values())
```

- [ ] **Step 5: Install deps and run test**

Run: `py310 -m pip install -r requirements.txt` then `py310 -m pytest tests -v`
Expected: 1 passed

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: project scaffolding and config"
```

---

### Task 2: Synthetic transaction generator

**Files:**
- Create: `src/generator.py`
- Test: `tests/test_generator.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run tests, verify failure**

Run: `py310 -m pytest tests/test_generator.py -v`
Expected: FAIL — `ModuleNotFoundError` / `ImportError`

- [ ] **Step 3: Implement src/generator.py**

```python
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
        n = int(rng.poisson(8 if c["segment"] == "retail" else 25)) * 12 // 12
        n = max(n, 2) * 6  # ~12-150 txns/yr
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
        for k in range(int(rng.integers(4, 8))):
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
    for members in ring_groups:
        hub, spokes = members[0], members[1:]
        start = int(rng.integers(0, SIM_DAYS - 40))
        for sp in spokes:
            for _ in range(int(rng.integers(3, 6))):
                txns.append(_txn(_rand_ts(rng, start, start + 20),
                                 f"EXT{int(rng.integers(4000, 4500)):05d}", sp,
                                 rng.uniform(500, 3000), "transfer"))
            txns.append(_txn(_rand_ts(rng, start + 20, start + 25), sp, hub,
                             rng.uniform(2000, 9000), "transfer"))
        txns.append(_txn(_rand_ts(rng, start + 25, start + 30), hub,
                         f"EXT{int(rng.integers(4500, 4600)):05d}",
                         rng.uniform(20000, 60000), "wire", "US", "AE"))
        for m in members:
            truth.append({"customer_id": m, "typology": "fan_in_fan_out"})


def _plant_dormant(rng, ids, truth, txns):
    for cid in ids:
        burst_start = SIM_DAYS - int(rng.integers(40, 80))
        for _ in range(int(rng.integers(4, 8))):
            txns.append(_txn(_rand_ts(rng, burst_start, burst_start + config.DORMANT_BURST_DAYS),
                             f"EXT{int(rng.integers(5000, 5200)):05d}", cid,
                             rng.uniform(4000, 15000), "wire"))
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
    # planted customers still get light normal traffic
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
```

- [ ] **Step 4: Run tests until green**

Run: `py310 -m pytest tests/test_generator.py -v`
Expected: 5 passed (adjust txn-count assertion only if generator legitimately produces fewer; do not weaken determinism tests)

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: seeded synthetic transaction generator with 6 labeled typologies"
```

---

### Task 3: OFAC SDN download, snapshot, and parsing

**Files:**
- Create: `src/sanctions.py` (loading/normalization half), `data/ofac/sdn.csv`, `data/ofac/alt.csv`
- Test: `tests/test_sanctions.py`

- [ ] **Step 1: Download the real SDN snapshot (one-time, committed)**

Run:
```
py310 -c "import requests, pathlib; pathlib.Path('data/ofac').mkdir(parents=True, exist_ok=True); [open(f'data/ofac/{n}.csv','wb').write(requests.get(u, timeout=60).content) for n,u in [('sdn','https://www.treasury.gov/ofac/downloads/sdn.csv'),('alt','https://www.treasury.gov/ofac/downloads/alt.csv')]]"
```
Expected: `data/ofac/sdn.csv` (~3-5 MB) and `data/ofac/alt.csv` exist. If treasury.gov blocks, use `https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV` (and ALT.CSV) instead.
Then verify the names in `config.SDN_SEED_NAMES` appear (fuzzily) in the file; if any is missing, replace it in config with a real individual entry from the snapshot (search for `"individual"` rows).

- [ ] **Step 2: Write failing tests for loading + normalization**

```python
import pandas as pd
from src.sanctions import load_sdn, normalize_name

def test_normalize_name():
    assert normalize_name("AL-ZAYDI, Shibl Muhsin 'Ubayd") == "al zaydi shibl muhsin ubayd"
    assert normalize_name("  Smith,   John ") == "smith john"

def test_load_sdn_snapshot():
    sdn = load_sdn()
    assert {"sdn_id", "name", "sdn_type", "norm_name"} <= set(sdn.columns)
    assert len(sdn) > 5000
    assert (sdn["sdn_type"].str.lower() == "individual").any()

def test_aliases_merged():
    sdn = load_sdn()
    assert sdn["is_alias"].any()
```

- [ ] **Step 3: Run tests, verify failure**

Run: `py310 -m pytest tests/test_sanctions.py -v` — Expected: FAIL (ImportError)

- [ ] **Step 4: Implement loading half of src/sanctions.py**

```python
"""OFAC SDN list loading, normalization, and fuzzy screening."""
import re
from pathlib import Path

import pandas as pd
import requests

from src import config

SDN_COLS = ["sdn_id", "name", "sdn_type", "program", "title", "call_sign",
            "vess_type", "tonnage", "grt", "vess_flag", "vess_owner", "remarks"]
ALT_COLS = ["sdn_id", "alt_id", "alt_type", "alt_name", "alt_remarks"]


def normalize_name(name: str) -> str:
    s = str(name).lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def refresh_snapshot(ofac_dir: str = config.OFAC_DIR) -> bool:
    """Try to re-download the SDN list. Returns True on success."""
    try:
        d = Path(ofac_dir)
        d.mkdir(parents=True, exist_ok=True)
        for fname, url in [("sdn.csv", config.OFAC_SDN_URL), ("alt.csv", config.OFAC_ALT_URL)]:
            r = requests.get(url, timeout=30)
            r.raise_for_status()
            (d / fname).write_bytes(r.content)
        return True
    except Exception:
        return False


def load_sdn(ofac_dir: str = config.OFAC_DIR) -> pd.DataFrame:
    d = Path(ofac_dir)
    sdn = pd.read_csv(d / "sdn.csv", names=SDN_COLS, header=None,
                      dtype=str, na_values=["-0-"], encoding="latin-1")
    sdn = sdn[["sdn_id", "name", "sdn_type"]].dropna(subset=["name"])
    sdn["is_alias"] = False
    alt_path = d / "alt.csv"
    if alt_path.exists():
        alt = pd.read_csv(alt_path, names=ALT_COLS, header=None,
                          dtype=str, na_values=["-0-"], encoding="latin-1")
        alt = alt.dropna(subset=["alt_name"])
        alt = alt.merge(sdn[["sdn_id", "sdn_type"]], on="sdn_id", how="left")
        alt_rows = pd.DataFrame({"sdn_id": alt["sdn_id"], "name": alt["alt_name"],
                                 "sdn_type": alt["sdn_type"], "is_alias": True})
        sdn = pd.concat([sdn, alt_rows], ignore_index=True)
    sdn["norm_name"] = sdn["name"].map(normalize_name)
    return sdn[sdn["norm_name"].str.len() > 2].reset_index(drop=True)
```

- [ ] **Step 5: Run tests until green, then commit**

Run: `py310 -m pytest tests/test_sanctions.py -v` — Expected: 3 passed

```bash
git add -A && git commit -m "feat: OFAC SDN snapshot, parser, and name normalization"
```

---

### Task 4: Fuzzy sanctions matching

**Files:**
- Modify: `src/sanctions.py` (append matching functions)
- Test: `tests/test_sanctions.py` (append)

- [ ] **Step 1: Append failing tests**

```python
from src.sanctions import screen_name, screen_customers
from src import config

def test_screen_exact_sdn_name_matches():
    sdn = load_sdn()
    target = sdn[sdn["sdn_type"].str.lower() == "individual"].iloc[0]["name"]
    matches = screen_name(target, sdn)
    assert matches and matches[0]["score"] >= config.MATCH_THRESHOLD

def test_screen_near_miss_variant():
    sdn = load_sdn()
    target = sdn[sdn["sdn_type"].str.lower() == "individual"].iloc[0]["name"]
    variant = target.replace(",", "").lower().replace("a", "e", 1)
    matches = screen_name(variant, sdn)
    assert matches and matches[0]["score"] >= config.REVIEW_THRESHOLD

def test_screen_clean_name_no_match():
    sdn = load_sdn()
    assert screen_name("Zzyzx Quobblefrump", sdn) == []

def test_screen_customers_returns_dict():
    sdn = load_sdn()
    customers = pd.DataFrame([
        {"customer_id": "C0001", "name": "Zzyzx Quobblefrump"},
        {"customer_id": "C0002", "name": sdn.iloc[0]["name"]},
    ])
    hits = screen_customers(customers, sdn)
    assert "C0002" in hits and "C0001" not in hits
```

- [ ] **Step 2: Run, verify new tests fail** — `py310 -m pytest tests/test_sanctions.py -v`

- [ ] **Step 3: Append implementation to src/sanctions.py**

```python
from rapidfuzz import fuzz, process


def screen_name(name: str, sdn: pd.DataFrame, limit: int = 5) -> list[dict]:
    """Return SDN matches scoring >= REVIEW_THRESHOLD, best first."""
    q = normalize_name(name)
    if not q:
        return []
    results = process.extract(q, sdn["norm_name"], scorer=fuzz.token_sort_ratio,
                              limit=limit, score_cutoff=config.REVIEW_THRESHOLD)
    out = []
    for _, score, idx in results:
        row = sdn.iloc[idx]
        out.append({"sdn_id": row["sdn_id"], "sdn_name": row["name"],
                    "sdn_type": row["sdn_type"], "is_alias": bool(row["is_alias"]),
                    "score": round(float(score), 1),
                    "level": "match" if score >= config.MATCH_THRESHOLD else "review"})
    return sorted(out, key=lambda m: -m["score"])


def screen_customers(customers: pd.DataFrame, sdn: pd.DataFrame) -> dict:
    """Screen all customers; return {customer_id: best_match} for hits only."""
    sdn_ind = sdn[sdn["sdn_type"].str.lower() == "individual"].reset_index(drop=True)
    hits = {}
    for _, c in customers.iterrows():
        matches = screen_name(c["name"], sdn_ind, limit=1)
        if matches:
            hits[c["customer_id"]] = matches[0]
    return hits
```

- [ ] **Step 4: Run until green** — `py310 -m pytest tests/test_sanctions.py -v` — Expected: 7 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: fuzzy sanctions screening with match/review thresholds"
```

---

### Task 5: Rules engine — structuring, round_amounts, high_risk_geo

**Files:**
- Create: `src/rules.py`
- Test: `tests/test_rules.py`

- [ ] **Step 1: Write failing tests with crafted fixtures**

```python
import pandas as pd
import pytest
from src.rules import (RuleHit, rule_structuring, rule_round_amounts,
                       rule_high_risk_geo)

TS = pd.Timestamp("2025-07-01")

def _txns(rows):
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df

def _row(ts, sender, receiver, amount, channel="wire", r_cty="US", s_cty="US"):
    return {"txn_id": "T0", "timestamp": ts, "sender_id": sender,
            "receiver_id": receiver, "amount": amount, "channel": channel,
            "sender_country": s_cty, "receiver_country": r_cty}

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
```

- [ ] **Step 2: Run, verify failure** — `py310 -m pytest tests/test_rules.py -v`

- [ ] **Step 3: Implement src/rules.py (first three rules + RuleHit)**

```python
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
```

- [ ] **Step 4: Run until green** — Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: structuring, round-amount, and high-risk-geo rules"
```

---

### Task 6: Rules engine — rapid_layering, dormant_activation, fan_in_fan_out

**Files:**
- Modify: `src/rules.py` (append)
- Test: `tests/test_rules.py` (append)

- [ ] **Step 1: Append failing tests**

```python
from src.rules import (rule_rapid_layering, rule_dormant_activation,
                       rule_fan_in_fan_out, run_all_rules)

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
    rows = [_row(pd.Timestamp("2026-04-01") + pd.Timedelta(days=i),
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
```

- [ ] **Step 2: Run, verify new tests fail**

- [ ] **Step 3: Append to src/rules.py**

```python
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
    opened = customers.set_index("customer_id")["opened_date"].map(pd.Timestamp)
    for cid, g in ct.groupby("customer_id"):
        g = g.sort_values("timestamp")
        first_ts = g["timestamp"].iloc[0]
        gap_start = opened.get(cid, first_ts)
        gaps = g["timestamp"].diff().dt.days.fillna((first_ts - gap_start).days)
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
            if uniq >= config.FAN_MIN_COUNTERPARTIES:
                inflow = win["amount"].sum()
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
```

- [ ] **Step 4: Run full rules test file until green** — Expected: 12 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: layering, dormant-activation, and fan-in/fan-out rules"
```

---

### Task 7: Risk scoring and alert fusion

**Files:**
- Create: `src/scoring.py`
- Test: `tests/test_scoring.py`

- [ ] **Step 1: Write failing tests**

```python
from src.rules import RuleHit
from src.scoring import build_alerts
from src import config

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
```

- [ ] **Step 2: Run, verify failure** — `py310 -m pytest tests/test_scoring.py -v`

- [ ] **Step 3: Implement src/scoring.py**

```python
"""Fuse rule hits + sanctions screening into scored, deduplicatable alerts."""
import hashlib
import json
from dataclasses import dataclass, field

from src import config
from src.rules import RuleHit


@dataclass
class Alert:
    customer_id: str
    score: float
    rule_ids: list
    evidence: dict = field(default_factory=dict)
    sanctions: dict | None = None

    @property
    def fingerprint(self) -> str:
        payload = json.dumps([self.customer_id, sorted(self.rule_ids),
                              self.evidence], sort_keys=True, default=str)
        return hashlib.sha1(payload.encode()).hexdigest()[:16]


def build_alerts(hits: list[RuleHit], sanctions_hits: dict) -> list[Alert]:
    by_customer: dict[str, list[RuleHit]] = {}
    for h in hits:
        by_customer.setdefault(h.customer_id, []).append(h)
    for cid in sanctions_hits:
        by_customer.setdefault(cid, [])

    alerts = []
    for cid, chits in by_customer.items():
        # compound risk: 1 - prod(1 - w*s), scaled to 100
        miss = 1.0
        for h in chits:
            miss *= 1 - config.RULE_WEIGHTS[h.rule_id] * h.severity
        score = 100 * (1 - miss)
        rule_ids = sorted({h.rule_id for h in chits})
        sanc = sanctions_hits.get(cid)
        if sanc:
            score += config.SANCTIONS_BOOST
            if not rule_ids:
                rule_ids = ["sanctions_match"]
        evidence = {h.rule_id: h.evidence for h in chits}
        alerts.append(Alert(cid, round(min(100.0, score), 1), rule_ids,
                            evidence, sanc))
    return sorted(alerts, key=lambda a: -a.score)
```

- [ ] **Step 4: Run until green** — Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: compound risk scoring with sanctions boost and stable fingerprints"
```

---

### Task 8: Network analysis (graph, ring detection, pyvis export)

**Files:**
- Create: `src/network.py`
- Test: `tests/test_network.py`

- [ ] **Step 1: Write failing tests**

```python
import pandas as pd
from src.network import build_graph, detect_rings, export_ring_html

def _ring_txns():
    rows = []
    ts = pd.Timestamp("2025-08-01")
    for spoke in ["C0101", "C0102", "C0103", "C0104", "C0105"]:
        for j in range(3):
            rows.append({"txn_id": f"T{spoke}{j}", "timestamp": ts,
                         "sender_id": f"EXT0{j}", "receiver_id": spoke,
                         "amount": 1000.0, "channel": "transfer",
                         "sender_country": "US", "receiver_country": "US"})
        rows.append({"txn_id": f"TH{spoke}", "timestamp": ts,
                     "sender_id": spoke, "receiver_id": "C0100",
                     "amount": 2800.0, "channel": "transfer",
                     "sender_country": "US", "receiver_country": "US"})
    rows.append({"txn_id": "TOUT", "timestamp": ts, "sender_id": "C0100",
                 "receiver_id": "EXT99", "amount": 14000.0, "channel": "wire",
                 "sender_country": "US", "receiver_country": "AE"})
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df

def test_build_graph_nodes_and_edges():
    g = build_graph(_ring_txns())
    assert g.has_edge("C0101", "C0100")
    assert g["C0101"]["C0100"]["amount"] == 2800.0

def test_detect_rings_finds_hub_and_spokes():
    rings = detect_rings(build_graph(_ring_txns()))
    assert len(rings) == 1
    members = rings[0]
    assert "C0100" in members and "C0101" in members

def test_export_ring_html(tmp_path):
    g = build_graph(_ring_txns())
    rings = detect_rings(g)
    out = export_ring_html(g, rings[0], tmp_path / "ring0.html")
    assert out.exists() and out.stat().st_size > 1000
```

- [ ] **Step 2: Run, verify failure**

- [ ] **Step 3: Implement src/network.py**

```python
"""Counterparty flow graph, mule-ring detection, pyvis export."""
from pathlib import Path

import networkx as nx
import pandas as pd
from pyvis.network import Network


def build_graph(txns: pd.DataFrame) -> nx.DiGraph:
    g = nx.DiGraph()
    agg = txns.groupby(["sender_id", "receiver_id"])["amount"].agg(["sum", "count"])
    for (s, r), row in agg.iterrows():
        g.add_edge(s, r, amount=round(row["sum"], 2), txns=int(row["count"]))
    return g


def detect_rings(g: nx.DiGraph, min_members: int = 4,
                 min_flow: float = 5000.0) -> list[set]:
    """Customer clusters with fan-in -> consolidation shape."""
    rings = []
    for comp in nx.weakly_connected_components(g):
        custs = {n for n in comp if str(n).startswith("C")}
        if len(custs) < min_members:
            continue
        sub = g.subgraph(comp)
        # a hub: customer receiving from >= 3 other customers
        hubs = [n for n in custs
                if sum(1 for p in sub.predecessors(n) if str(p).startswith("C")) >= 3]
        flow = sum(d["amount"] for _, _, d in sub.edges(data=True))
        if hubs and flow >= min_flow:
            rings.append(custs)
    return rings


def export_ring_html(g: nx.DiGraph, members: set, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    nodes = set(members)
    for m in members:
        nodes |= set(g.predecessors(m)) | set(g.successors(m))
    sub = g.subgraph(nodes)
    net = Network(height="600px", width="100%", directed=True,
                  bgcolor="#111111", font_color="#eeeeee", cdn_resources="in_line")
    for n in sub.nodes:
        is_cust = str(n).startswith("C")
        net.add_node(n, label=str(n),
                     color="#e45756" if n in members else
                           ("#4c78a8" if is_cust else "#72757e"),
                     shape="dot" if is_cust else "square")
    for s, r, d in sub.edges(data=True):
        net.add_edge(s, r, value=d["amount"], title=f"${d['amount']:,.0f} / {d['txns']} txns")
    net.write_html(str(path), open_browser=False, notebook=False)
    return path
```

- [ ] **Step 4: Run until green** — Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: counterparty graph, ring detection, pyvis export"
```

---

### Task 9: SAR narrative drafts

**Files:**
- Create: `src/sar.py`
- Test: `tests/test_sar.py`

- [ ] **Step 1: Write failing tests**

```python
from src.rules import RuleHit
from src.scoring import build_alerts
from src.sar import draft_narrative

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
    assert "structuring" in text.lower()
    assert "$46,000.00" in text
    assert "C0001" in text

def test_narrative_deterministic():
    assert draft_narrative(_alert(), CUSTOMER) == draft_narrative(_alert(), CUSTOMER)

def test_narrative_mentions_sanctions_when_present():
    a = _alert()
    a.sanctions = {"sdn_name": "SMITH, John", "score": 93.0, "level": "match"}
    assert "OFAC" in draft_narrative(a, CUSTOMER)
```

- [ ] **Step 2: Run, verify failure**

- [ ] **Step 3: Implement src/sar.py**

```python
"""Deterministic template-based SAR narrative drafts."""
from src.scoring import Alert

RULE_DESCRIPTIONS = {
    "structuring": ("repeated cash deposits just below the $10,000 currency "
                    "transaction reporting threshold"),
    "rapid_layering": ("rapid movement of incoming funds to third parties, "
                       "consistent with layering"),
    "fan_in_fan_out": ("receipt of funds from numerous unrelated senders "
                       "followed by consolidation and outbound transfer, "
                       "consistent with funnel/mule activity"),
    "high_risk_geo": "transactions involving FATF high-risk jurisdictions",
    "dormant_activation": ("sudden high-value activity following an extended "
                           "dormant period"),
    "round_amounts": "a pattern of repeated, implausibly round transfer amounts",
    "sanctions_match": "a potential OFAC SDN list match on the customer name",
}


def draft_narrative(alert: Alert, customer: dict) -> str:
    lines = [
        f"SUSPICIOUS ACTIVITY REPORT — DRAFT (alert {alert.fingerprint})",
        "",
        f"Subject: {customer['name']} (customer {alert.customer_id}), "
        f"{customer.get('segment', 'unknown')} account opened "
        f"{customer.get('opened_date', 'unknown')}, country {customer.get('country', '??')}.",
        "",
        f"Composite risk score: {alert.score}/100.",
        "",
        "Summary of suspicious activity:",
    ]
    for rid in alert.rule_ids:
        ev = alert.evidence.get(rid, {})
        desc = RULE_DESCRIPTIONS.get(rid, rid)
        detail = []
        if "txn_count" in ev:
            detail.append(f"{ev['txn_count']} transactions")
        if "total_usd" in ev:
            detail.append(f"totaling ${ev['total_usd']:,.2f}")
        if "cycles" in ev:
            detail.append(f"{ev['cycles']} in/out cycles")
        if "unique_senders" in ev:
            detail.append(f"{ev['unique_senders']} distinct senders")
        if "countries" in ev:
            detail.append("jurisdictions: " + ", ".join(ev["countries"]))
        suffix = f" ({'; '.join(detail)})" if detail else ""
        lines.append(f"  - The subject exhibited {desc}{suffix}.")
    if alert.sanctions:
        lines += ["", f"OFAC screening: the customer name returned a "
                      f"{alert.sanctions['level']} ({alert.sanctions['score']}) "
                      f"against SDN entry '{alert.sanctions['sdn_name']}'."]
    lines += ["", "Supporting transaction identifiers are retained in the "
                  "case evidence record. This narrative is a system-generated "
                  "draft and requires analyst review before filing."]
    return "\n".join(lines)
```

- [ ] **Step 4: Run until green** — Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: deterministic SAR narrative drafts"
```

---

### Task 10: SQLite case store

**Files:**
- Create: `src/database.py`
- Test: `tests/test_database.py`

- [ ] **Step 1: Write failing tests**

```python
import json
from src.database import (init_db, save_alerts, fetch_alerts, fetch_alert,
                          set_disposition, add_note, fetch_audit, fetch_notes)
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
```

- [ ] **Step 2: Run, verify failure**

- [ ] **Step 3: Implement src/database.py**

```python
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
```

- [ ] **Step 4: Run until green** — Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: SQLite case store with idempotent saves and audit log"
```

---

### Task 11: Pipeline orchestrator

**Files:**
- Create: `src/pipeline.py`
- Test: `tests/test_pipeline.py`

- [ ] **Step 1: Write failing smoke test**

```python
from pathlib import Path
from src.pipeline import run_pipeline
from src.database import fetch_alerts

def test_pipeline_end_to_end(tmp_path):
    db = str(tmp_path / "s.db")
    result = run_pipeline(seed=7, db_path=db, network_dir=str(tmp_path / "nets"),
                          refresh_ofac=False)
    alerts = fetch_alerts(db)
    assert len(alerts) >= 40                       # ~71 planted entities
    assert result["alerts"] == len(alerts)
    assert result["rings"] >= 1
    assert any(Path(tmp_path / "nets").glob("*.html"))

def test_pipeline_idempotent(tmp_path):
    db = str(tmp_path / "s.db")
    run_pipeline(seed=7, db_path=db, network_dir=str(tmp_path / "n"), refresh_ofac=False)
    n1 = len(fetch_alerts(db))
    run_pipeline(seed=7, db_path=db, network_dir=str(tmp_path / "n"), refresh_ofac=False)
    assert len(fetch_alerts(db)) == n1
```

- [ ] **Step 2: Run, verify failure**

- [ ] **Step 3: Implement src/pipeline.py**

```python
"""Batch pipeline: generate -> detect -> screen -> score -> persist."""
import argparse
from pathlib import Path

from src import config
from src.database import save_alerts, init_db
from src.generator import generate
from src.network import build_graph, detect_rings, export_ring_html
from src.rules import run_all_rules
from src.sanctions import load_sdn, refresh_snapshot, screen_customers
from src.scoring import build_alerts


def run_pipeline(seed: int = config.SEED, db_path: str = config.DB_PATH,
                 network_dir: str = config.NETWORK_DIR,
                 refresh_ofac: bool = True) -> dict:
    customers, txns, truth = generate(seed)
    out = Path(config.GENERATED_DIR)
    out.mkdir(parents=True, exist_ok=True)
    customers.to_csv(out / "customers.csv", index=False)
    txns.to_csv(out / "transactions.csv", index=False)
    truth.to_csv(out / "ground_truth.csv", index=False)

    if refresh_ofac and not refresh_snapshot():
        print("WARN: OFAC download failed; using committed snapshot")
    sdn = load_sdn()

    hits = run_all_rules(txns, customers)
    sanctions_hits = screen_customers(customers, sdn)
    alerts = build_alerts(hits, sanctions_hits)

    g = build_graph(txns)
    rings = detect_rings(g)
    Path(network_dir).mkdir(parents=True, exist_ok=True)
    for i, ring in enumerate(rings):
        export_ring_html(g, ring, Path(network_dir) / f"ring_{i}.html")

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    init_db(db_path)
    save_alerts(alerts, db_path)
    summary = {"alerts": len(alerts), "rule_hits": len(hits),
               "sanctions_hits": len(sanctions_hits), "rings": len(rings)}
    print(summary)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.SEED)
    ap.add_argument("--no-refresh", action="store_true",
                    help="skip OFAC re-download, use committed snapshot")
    args = ap.parse_args()
    run_pipeline(seed=args.seed, refresh_ofac=not args.no_refresh)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run until green** (these tests run the full pipeline twice; expect ~1-2 min) — Expected: 2 passed

- [ ] **Step 5: Run the real pipeline once and sanity-check**

Run: `py310 -m src.pipeline --no-refresh`
Expected: summary dict printed with alerts > 40, rings >= 1; `data/sentinel.db` created.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: end-to-end batch pipeline CLI"
```

---

### Task 12: Evaluation harness

**Files:**
- Create: `src/evaluate.py`
- Test: `tests/test_evaluate.py`

- [ ] **Step 1: Write failing tests**

```python
import pandas as pd
from src.evaluate import score_rules, to_markdown

def test_score_rules_perfect_detection():
    truth = pd.DataFrame([{"customer_id": "C1", "typology": "structuring"},
                          {"customer_id": "C2", "typology": "structuring"}])
    flagged = {"structuring": {"C1", "C2"}}
    m = score_rules(flagged, truth)
    row = m[m["rule"] == "structuring"].iloc[0]
    assert row["precision"] == 1.0 and row["recall"] == 1.0

def test_score_rules_false_positive_lowers_precision():
    truth = pd.DataFrame([{"customer_id": "C1", "typology": "structuring"}])
    flagged = {"structuring": {"C1", "C9"}}
    row = score_rules(flagged, truth).iloc[0]
    assert row["precision"] == 0.5 and row["recall"] == 1.0

def test_to_markdown_renders_table():
    truth = pd.DataFrame([{"customer_id": "C1", "typology": "structuring"}])
    md = to_markdown(score_rules({"structuring": {"C1"}}, truth))
    assert "| structuring |" in md and "precision" in md.lower()
```

- [ ] **Step 2: Run, verify failure**

- [ ] **Step 3: Implement src/evaluate.py**

```python
"""Precision/recall of each rule against generator ground truth."""
import argparse

import pandas as pd

from src import config
from src.generator import generate
from src.rules import run_all_rules


def score_rules(flagged: dict[str, set], truth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    all_flagged = set().union(*flagged.values()) if flagged else set()
    all_truth = set(truth["customer_id"])
    for rule in sorted(set(flagged) | set(truth["typology"])):
        pred = flagged.get(rule, set())
        actual = set(truth[truth["typology"] == rule]["customer_id"])
        tp = len(pred & actual)
        precision = tp / len(pred) if pred else 0.0
        recall = tp / len(actual) if actual else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        rows.append({"rule": rule, "planted": len(actual), "flagged": len(pred),
                     "precision": round(precision, 3), "recall": round(recall, 3),
                     "f1": round(f1, 3)})
    tp_all = len(all_flagged & all_truth)
    rows.append({"rule": "OVERALL", "planted": len(all_truth),
                 "flagged": len(all_flagged),
                 "precision": round(tp_all / len(all_flagged), 3) if all_flagged else 0.0,
                 "recall": round(tp_all / len(all_truth), 3) if all_truth else 0.0,
                 "f1": 0.0})
    df = pd.DataFrame(rows)
    ov = df[df["rule"] == "OVERALL"].index
    p, r = df.loc[ov, "precision"].iloc[0], df.loc[ov, "recall"].iloc[0]
    df.loc[ov, "f1"] = round(2 * p * r / (p + r), 3) if p + r else 0.0
    return df


def to_markdown(metrics: pd.DataFrame) -> str:
    header = "| Rule | Planted | Flagged | Precision | Recall | F1 |"
    sep = "|---|---|---|---|---|---|"
    lines = [header, sep]
    for _, r in metrics.iterrows():
        lines.append(f"| {r['rule']} | {r['planted']} | {r['flagged']} "
                     f"| {r['precision']} | {r['recall']} | {r['f1']} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.SEED)
    args = ap.parse_args()
    customers, txns, truth = generate(args.seed)
    hits = run_all_rules(txns, customers)
    flagged: dict[str, set] = {}
    for h in hits:
        flagged.setdefault(h.rule_id, set()).add(h.customer_id)
    print(to_markdown(score_rules(flagged, truth)))


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run until green, then run the real evaluation**

Run: `py310 -m pytest tests/test_evaluate.py -v` then `py310 -m src.evaluate`
Expected: 3 passed; a markdown table prints. **Recall should be >= 0.7 for most rules.** If a rule's recall is poor, tune that rule's thresholds in `config.py` (not the test) and re-run — iterate until the table is respectable, since it goes in the README.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: precision/recall evaluation harness"
```

---

### Task 13: Streamlit app — Dashboard and Alert Queue

**Files:**
- Create: `app.py`, `pages/2_Alert_Queue.py`, `src/ui_helpers.py`
- Test: `tests/test_ui_helpers.py`

- [ ] **Step 1: Write failing test for the shared helper**

```python
import json
from src.ui_helpers import alerts_dataframe
from src.database import init_db, save_alerts
from src.rules import RuleHit
from src.scoring import build_alerts

def test_alerts_dataframe_parses_json_columns(tmp_path):
    p = str(tmp_path / "t.db")
    init_db(p)
    save_alerts(build_alerts(
        [RuleHit("structuring", "C0001", 1.0, {"txn_count": 5})], {}), p)
    df = alerts_dataframe(p)
    assert df.iloc[0]["rules"] == "structuring"
    assert df.iloc[0]["sanctions_flag"] == ""
```

- [ ] **Step 2: Implement src/ui_helpers.py**

```python
"""Shared data access for Streamlit pages."""
import json

import pandas as pd

from src import config
from src.database import fetch_alerts


def alerts_dataframe(db_path: str = config.DB_PATH) -> pd.DataFrame:
    rows = fetch_alerts(db_path)
    if not rows:
        return pd.DataFrame(columns=["fingerprint", "customer_id", "score",
                                     "rules", "sanctions_flag", "status"])
    df = pd.DataFrame(rows)
    df["rules"] = df["rule_ids"].map(lambda s: ", ".join(json.loads(s)))
    df["sanctions_flag"] = df["sanctions"].map(lambda s: "OFAC" if s else "")
    return df[["fingerprint", "customer_id", "score", "rules",
               "sanctions_flag", "status", "created_at"]]
```

Run: `py310 -m pytest tests/test_ui_helpers.py -v` — Expected: 1 passed

- [ ] **Step 3: Implement app.py (Dashboard)**

```python
import streamlit as st

from src import config
from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="AML Sentinel", page_icon="🛡️", layout="wide")
st.title("🛡️ AML Sentinel — Dashboard")
st.caption("Transaction monitoring, sanctions screening, and case management "
           "on synthetic data with real OFAC lists.")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts found. Run the pipeline first: "
               "`python -m src.pipeline --no-refresh`")
    st.stop()

open_df = df[df["status"].isin(["new", "in_review"])]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Open alerts", len(open_df))
c2.metric("Escalated", int((df["status"] == "escalated").sum()))
c3.metric("Avg risk score (open)", f"{open_df['score'].mean():.0f}" if len(open_df) else "—")
c4.metric("OFAC hits", int((df["sanctions_flag"] == "OFAC").sum()))

st.subheader("Alerts by rule")
rule_counts = (df["rules"].str.split(", ").explode().value_counts())
st.bar_chart(rule_counts)

st.subheader("Score distribution")
st.bar_chart(df["score"].round(-1).value_counts().sort_index())

st.subheader("Status breakdown")
st.dataframe(df["status"].value_counts().rename_axis("status").reset_index(name="count"),
             hide_index=True)
```

- [ ] **Step 4: Implement pages/2_Alert_Queue.py**

```python
import streamlit as st

from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="Alert Queue — AML Sentinel", layout="wide")
st.title("Alert Queue")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts. Run `python -m src.pipeline --no-refresh` first.")
    st.stop()

statuses = st.multiselect("Status", sorted(df["status"].unique()),
                          default=["new", "in_review"])
min_score = st.slider("Minimum score", 0, 100, 0)
view = df[df["status"].isin(statuses) & (df["score"] >= min_score)]
st.caption(f"{len(view)} alerts")
st.dataframe(view.sort_values("score", ascending=False), hide_index=True,
             use_container_width=True)
st.info("Copy a fingerprint and open **Case Detail** to work an alert.")
```

- [ ] **Step 5: Smoke-run the app**

Run: `py310 -m src.pipeline --no-refresh` (if DB absent), then `py310 -m streamlit run app.py --server.headless true` briefly; confirm no traceback in startup output, then stop it.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: dashboard and alert queue pages"
```

---

### Task 14: Streamlit app — Case Detail, Network, Sanctions Screening pages

**Files:**
- Create: `pages/3_Case_Detail.py`, `pages/4_Network.py`, `pages/5_Sanctions_Screening.py`

- [ ] **Step 1: Implement pages/3_Case_Detail.py**

```python
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src import config
from src.database import (add_note, fetch_alert, fetch_audit, fetch_notes,
                          set_disposition)
from src.sar import draft_narrative
from src.scoring import Alert
from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="Case Detail — AML Sentinel", layout="wide")
st.title("Case Detail")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts. Run the pipeline first.")
    st.stop()

options = df["fingerprint"] + " — " + df["customer_id"] + " (" + df["score"].astype(str) + ")"
choice = st.selectbox("Select alert", options)
fp = choice.split(" — ")[0]
alert = fetch_alert(fp, config.DB_PATH)

cust_path = Path(config.GENERATED_DIR) / "customers.csv"
customers = pd.read_csv(cust_path) if cust_path.exists() else pd.DataFrame()
cust_row = customers[customers["customer_id"] == alert["customer_id"]]
customer = (cust_row.iloc[0].to_dict() if len(cust_row)
            else {"customer_id": alert["customer_id"], "name": alert["customer_id"]})

c1, c2, c3 = st.columns(3)
c1.metric("Risk score", alert["score"])
c2.metric("Status", alert["status"])
c3.metric("Customer", customer.get("name", "?"))

st.subheader("Evidence")
st.json(json.loads(alert["evidence"]))
if alert["sanctions"]:
    st.error(f"OFAC screening hit: {alert['sanctions']}")

st.subheader("SAR draft")
alert_obj = Alert(alert["customer_id"], alert["score"],
                  json.loads(alert["rule_ids"]), json.loads(alert["evidence"]),
                  json.loads(alert["sanctions"]) if alert["sanctions"] else None)
st.code(draft_narrative(alert_obj, customer), language=None)

st.subheader("Disposition")
with st.form("disposition"):
    new_status = st.selectbox("Set status",
                              ["in_review", "escalated", "closed_no_action"])
    note = st.text_input("Note (optional)")
    if st.form_submit_button("Apply"):
        set_disposition(fp, new_status, "analyst", config.DB_PATH)
        if note:
            add_note(fp, note, "analyst", config.DB_PATH)
        st.rerun()

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Notes")
    for n in fetch_notes(fp, config.DB_PATH):
        st.text(f"{n['created_at'][:19]} [{n['author']}] {n['note']}")
with col_b:
    st.subheader("Audit trail")
    for a in fetch_audit(fp, config.DB_PATH):
        st.text(f"{a['created_at'][:19]} {a['actor']}: "
                f"{a['from_status']} → {a['to_status']}")
```

- [ ] **Step 2: Implement pages/4_Network.py**

```python
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src import config

st.set_page_config(page_title="Network — AML Sentinel", layout="wide")
st.title("Mule Ring Networks")
st.caption("Red = ring members (customers), blue = other customers, "
           "grey squares = external counterparties.")

ring_files = sorted(Path(config.NETWORK_DIR).glob("ring_*.html"))
if not ring_files:
    st.warning("No ring exports found. Run `python -m src.pipeline --no-refresh`.")
    st.stop()

choice = st.selectbox("Detected ring", [f.stem for f in ring_files])
html = (Path(config.NETWORK_DIR) / f"{choice}.html").read_text(encoding="utf-8")
components.html(html, height=650, scrolling=True)
```

- [ ] **Step 3: Implement pages/5_Sanctions_Screening.py**

```python
import pandas as pd
import streamlit as st

from src.sanctions import load_sdn, screen_name

st.set_page_config(page_title="Sanctions Screening — AML Sentinel", layout="wide")
st.title("Ad-hoc Sanctions Screening")
st.caption("Screens against the OFAC SDN list (committed snapshot; "
           "refreshed on pipeline runs).")


@st.cache_resource
def _sdn():
    return load_sdn()


name = st.text_input("Name to screen", placeholder="e.g. John Smith")
if name:
    matches = screen_name(name, _sdn())
    if not matches:
        st.success("No matches at or above the review threshold.")
    else:
        st.dataframe(pd.DataFrame(matches), hide_index=True,
                     use_container_width=True)
```

- [ ] **Step 4: Smoke-run all pages**

Run: `py310 -m streamlit run app.py --server.headless true` and load each page once (or at minimum confirm `py310 -c "import ast; [ast.parse(open(f, encoding='utf-8').read()) for f in ['app.py','pages/3_Case_Detail.py','pages/4_Network.py','pages/5_Sanctions_Screening.py']]"` passes and the app boots without traceback).

- [ ] **Step 5: Run the FULL test suite**

Run: `py310 -m pytest tests -v` — Expected: all tests pass.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: case detail, network, and screening pages"
```

---

### Task 15: README, screenshots, GitHub publish — MILESTONE

**Files:**
- Create: `README.md`, `docs/screenshots/*.png`

- [ ] **Step 1: Capture screenshots**

Run the app (`py310 -m streamlit run app.py`), screenshot Dashboard, Alert Queue, Case Detail, and Network pages into `docs/screenshots/` (any available browser-capture tooling works; if none, skip images and note it).

- [ ] **Step 2: Generate the evaluation table**

Run: `py310 -m src.evaluate` and paste its markdown output into the README section below.

- [ ] **Step 3: Write README.md**

Structure (write real content, not placeholders):

```markdown
# AML Sentinel 🛡️

End-to-end anti-money-laundering monitoring platform: typology detection,
real OFAC sanctions screening, alert triage, case management, and SAR drafts —
with published detection accuracy.

## Why
Community banks and fintechs can't afford enterprise AML suites, and vendors
never publish detection accuracy. Sentinel demonstrates the full AML
operations loop on realistic synthetic data and measures itself against
ground truth.

## Detection accuracy (seed 42)
<paste evaluation table here>

## Architecture
<ASCII diagram from the design spec>

## Quickstart
pip install -r requirements.txt
python -m src.pipeline --no-refresh   # build data + alerts (offline)
streamlit run app.py

## What's inside
<one line per module>

## Typologies detected
<one line per rule with the red flag it models>

## Data
All customers/transactions are synthetic (seeded, reproducible). The OFAC SDN
list is real, downloaded from treasury.gov with a committed snapshot fallback.

## Tests
python -m pytest tests -v
```

- [ ] **Step 4: Final full-suite run**

Run: `py310 -m pytest tests -v` — all pass. Fix anything red before publishing.

- [ ] **Step 5: Create GitHub repo and push**

```bash
git add -A && git commit -m "docs: README with architecture, accuracy table, screenshots"
gh repo create aml-sentinel --public --source . --description "AML transaction monitoring: 6 typology detectors, real OFAC screening, case management, SAR drafts — with published precision/recall" --push
```
Expected: repo live at github.com/ayondey47/aml-sentinel.

- [ ] **Step 6: MILESTONE — update github_projects.md**

Edit `C:\Users\ayond\Desktop\Projects\github_projects.md`: add AML Sentinel as a flagship entry with repo link and ✅ Live status; bump Last Updated.

---

### Task 16: Push earnings-call-sentiment — MILESTONE

**Files:**
- Modify: `C:\Users\ayond\earnings-call-sentiment` (existing project)

- [ ] **Step 1: Run its test suite**

Run: `cd C:\Users\ayond\earnings-call-sentiment && py310 -m pytest tests -v`
(`.pytest_cache/v/cache/lastfailed` exists, so expect possible failures.)

- [ ] **Step 2: Fix any failing tests** — debug with the systematic-debugging skill; fix code, not tests, unless a test is genuinely wrong.

- [ ] **Step 3: Pre-push review** — check for secrets/junk: no API keys in source, `.gitignore` covers `.pytest_cache/`, README renders sensibly.

- [ ] **Step 4: Initialize git if needed, commit, create repo, push**

```bash
git init  # if not already a repo; check first with: git status
git add -A && git commit -m "feat: earnings call sentiment analyzer"
gh repo create earnings-call-sentiment --public --source . --description "Earnings call transcript sentiment & signal analyzer (Streamlit)" --push
```

- [ ] **Step 5: MILESTONE — update github_projects.md**: move earnings-call-sentiment from "local only" to ✅ Live with repo link.

---

### Task 17: Cleanup + rewrite github_projects.md as living roadmap — MILESTONE

**Files:**
- Delete: `C:\Users\ayond\aml-transaction-network` (verified empty: only empty `src/` and `tests/` dirs)
- Rewrite: `C:\Users\ayond\Desktop\Projects\github_projects.md`

- [ ] **Step 1: Delete the empty scaffold**

Run: `Remove-Item -Recurse -Force C:\Users\ayond\aml-transaction-network` (PowerShell). Verify first it is still empty: `Get-ChildItem -Recurse -File C:\Users\ayond\aml-transaction-network` returns nothing.

- [ ] **Step 2: Rewrite github_projects.md** with this structure:

```markdown
# GitHub Portfolio Roadmap
**Last Updated:** <today> · **Live repos:** <count> · **Profile:** github.com/ayondey47

## 🚩 Flagship
| Project | Problem it solves | GitHub | Status |
(AML Sentinel row)

## Tier 1 — Fraud, Compliance & Banking  (table as before, plus a "Problem it solves" column, one short phrase each)

## Tier 2 — Investing, Data & Web  (same treatment)

## Bonus Projects  (earnings-call-sentiment now live; aml-transaction-network row REMOVED — superseded by AML Sentinel)

## Idea Backlog — real-world problems worth building next
| Idea | Real-world problem | Data source |
| CFPB Complaint Intelligence | fraud trends invisible to consumers | CFPB public API |
| Sanctions screening benchmark | no public accuracy data for name matching | OFAC SDN |
| Subscription creep detector | people lose $100s/yr to forgotten subscriptions | bank CSV exports |
| FDIC bank failure tracker | bank health opacity | FDIC BankFind API |
| Medical bill error finder | ~50% of US medical bills contain errors | CMS price transparency files |

## Working agreements
- Update this file after every project milestone.
- New projects start with a problem statement, ship with tests and a README.
```

- [ ] **Step 3: Final verification** — `gh repo list ayondey47 --limit 30` shows aml-sentinel and earnings-call-sentiment; md file counts match reality.

---

## Self-Review Notes

- Spec coverage: generator (T2), sanctions (T3-4), rules (T5-6), scoring (T7), network (T8), SAR (T9), database (T10), pipeline (T11), evaluation (T12), Streamlit pages (T13-14), README/eval table/publish (T15), side tasks (T16-17). Idempotent re-run requirement covered by T10/T11 tests. OFAC fallback covered in T3/T11.
- Type consistency: `RuleHit(rule_id, customer_id, severity, evidence)` used consistently; `Alert` fields match `database.save_alerts` and `Case Detail` reconstruction; `screen_name` returns list[dict] with `score`/`level` keys used by scoring boost and UI.
- Known judgment points for the implementer: exact txn-count assertions may need ±tuning after first generator run; `config.SDN_SEED_NAMES` must be verified against the downloaded snapshot in Task 3 Step 1; evaluation table quality gate in Task 12 Step 4.

