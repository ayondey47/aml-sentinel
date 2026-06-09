# AML Sentinel 🛡️

End-to-end anti-money-laundering monitoring platform: typology detection, real
OFAC sanctions screening, alert triage, case management with an audit trail,
and SAR narrative drafts — with **published detection accuracy**.

![Dashboard](docs/screenshots/dashboard.png)

## Why

Community banks and small fintechs can't afford enterprise AML suites (NICE
Actimize, Verafin), and vendors never publish detection accuracy. Analysts
everywhere drown in false-positive alerts. Sentinel demonstrates the complete
AML operations loop on realistic synthetic data and measures itself against
ground truth — the metric enterprise tools never show you.

## Detection accuracy (seed 42)

Every generated dataset embeds labeled laundering typologies, so detection
quality is measurable, not anecdotal:

| Rule | Planted | Flagged | Precision | Recall | F1 |
|---|---|---|---|---|---|
| dormant_activation | 8 | 9 | 0.889 | 1.0 | 0.941 |
| fan_in_fan_out | 21 | 22 | 0.818 | 0.857 | 0.837 |
| high_risk_geo | 10 | 10 | 1.0 | 1.0 | 1.0 |
| rapid_layering | 10 | 10 | 1.0 | 1.0 | 1.0 |
| round_amounts | 10 | 10 | 1.0 | 1.0 | 1.0 |
| structuring | 12 | 12 | 1.0 | 1.0 | 1.0 |
| **OVERALL** | **71** | **72** | **0.944** | **0.958** | **0.951** |

The fan-in/fan-out misses are the three ring *hubs* — they receive from only
six spokes each, below the rule's sender threshold. The network analyzer
catches them instead via customer-to-customer graph ring detection.

Reproduce: `python -m src.evaluate`

## Architecture

```
[generator] → 50k seeded synthetic txns + ground-truth labels
     │
[pipeline: python -m src.pipeline]
     ├─ [rules engine]   6 typology detectors → hits with evidence
     ├─ [sanctions]      real OFAC SDN list, fuzzy name screening
     ├─ [scoring]        compound risk score + sanctions boost → alerts
     ├─ [network]        customer-flow graph, mule-ring detection
     └─ → SQLite (alerts, cases, notes, audit log)
     │
[Streamlit app] Dashboard · Alert Queue · Case Detail (SAR draft,
                disposition, audit) · Network · Sanctions Screening
```

## Quickstart

```bash
pip install -r requirements.txt
python -m src.pipeline --no-refresh   # build data + alerts (fully offline)
streamlit run app.py
```

`--no-refresh` uses the committed OFAC snapshot; omit it to re-download the
live SDN list from treasury.gov (falls back to the snapshot on failure).

## Typologies detected

| Rule | Red flag it models |
|---|---|
| `structuring` | repeated cash deposits just under the $10,000 CTR threshold |
| `rapid_layering` | funds in and back out within 48h at matching amounts |
| `fan_in_fan_out` | many unrelated senders → consolidation → outbound transfer (funnel/mule) |
| `dormant_activation` | long-idle account suddenly moves large volumes |
| `high_risk_geo` | repeated flows involving FATF high-risk jurisdictions |
| `round_amounts` | implausibly round repeated transfer amounts |

Plus OFAC SDN name screening (exact + token-sorted Jaro-Winkler via rapidfuzz,
match/review thresholds) and graph-based mule-ring detection (networkx, with
interactive pyvis visualizations):

![Mule ring network](docs/screenshots/network.png)

![Alert queue](docs/screenshots/alert_queue.png)

## What's inside

| Module | Responsibility |
|---|---|
| `src/generator.py` | seeded synthetic customers/transactions with labeled typologies |
| `src/sanctions.py` | OFAC SDN download, parsing, normalization, fuzzy screening |
| `src/rules.py` | six typology detectors emitting evidence trails |
| `src/scoring.py` | compound risk scoring, stable alert fingerprints |
| `src/network.py` | counterparty graph, ring detection, pyvis export |
| `src/sar.py` | deterministic SAR narrative drafts |
| `src/database.py` | SQLite case store: dispositions, notes, audit log |
| `src/pipeline.py` | batch orchestrator (idempotent — re-runs preserve analyst work) |
| `src/evaluate.py` | precision/recall harness vs ground truth |

## Data

All customers and transactions are **synthetic** (seeded RNG, byte-identical
re-runs). The OFAC SDN list is **real**, from treasury.gov. A handful of
generated customers carry real SDN names so screening has true positives.

## Tests

```bash
python -m pytest tests -v   # 48 tests
```
