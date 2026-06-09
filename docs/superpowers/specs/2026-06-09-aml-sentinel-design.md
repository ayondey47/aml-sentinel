# AML Sentinel — Design Spec

**Date:** 2026-06-09
**Status:** Approved direction (Streamlit UI per user revision)
**Repo:** `aml-sentinel` (to be published at github.com/ayondey47/aml-sentinel)

## Problem Statement

Community banks, credit unions, and small fintechs cannot afford enterprise AML suites (NICE Actimize, Verafin), and AML analysts industry-wide drown in false-positive alerts. Vendors never publish detection accuracy. AML Sentinel demonstrates the complete AML operations loop — typology detection, sanctions screening, alert triage, case disposition, SAR drafting — on realistic data, with **published precision/recall per detection rule**.

## Scope

A single Python repo containing a batch detection pipeline, a SQLite case store, and a multipage Streamlit app. No paid APIs, no LLM dependencies, fully reproducible offline.

Out of scope: real customer data, authentication/multi-user support, deployment infrastructure, machine-learning models (rules-based by design — explainability is the point in AML).

## Architecture

```
[generator] → transactions.csv + customers.csv + ground_truth.csv (seeded RNG)
     │
[pipeline CLI: python -m src.pipeline]
     ├─ [rules engine]      6 typology detectors → rule hits with evidence
     ├─ [sanctions]         OFAC SDN fuzzy screening of customer names
     ├─ [scoring]           fuse hits per customer → scored alerts
     ├─ [network]           counterparty graph, ring detection
     └─ writes alerts/cases → data/sentinel.db (SQLite)
     │
[Streamlit app: streamlit run app.py]
     pages: 1_Dashboard, 2_Alert_Queue, 3_Case_Detail, 4_Network, 5_Sanctions_Screening
     │
[evaluation: python -m src.evaluate] → precision/recall table vs ground truth → README
```

## Components

### 1. `src/generator.py` — Synthetic transaction generator
- ~500 customers (name, country, account opened date, declared activity profile), ~50,000 transactions over a simulated 12 months.
- Seeded RNG (`--seed`, default 42) → byte-identical output.
- Plants six labeled typologies among normal traffic; every planted entity/transaction recorded in `ground_truth.csv`:
  1. **Structuring** — repeated cash deposits just under $10,000 within short windows.
  2. **Rapid layering** — funds in and out within 0–2 days through pass-through accounts.
  3. **Mule rings** — fan-in from many senders → consolidation → fan-out (connected subgraphs).
  4. **Dormant activation** — long-idle accounts suddenly moving large volumes.
  5. **High-risk geography** — corridors involving FATF high-risk jurisdictions.
  6. **Round amounts** — implausibly round repeated transfers.
- A small set of customer names are near-misses of real OFAC SDN entries (e.g., transliteration variants) to exercise screening.

### 2. `src/sanctions.py` — OFAC screening
- Downloads the real OFAC SDN list (sdn.csv + alt.csv from treasury.gov); a snapshot is committed under `data/ofac/` as offline fallback (download failure → use snapshot, warn).
- Name normalization (case, punctuation, token order), alias expansion.
- Matching: exact → token-sorted Jaro-Winkler (rapidfuzz) → phonetic assist; configurable match threshold (default 90) and review threshold (default 80).
- Output: matches with score, matched SDN entry, and match method.

### 3. `src/rules.py` — Rules engine
- One detector function per typology, common signature: `(transactions_df, customers_df, config) -> list[RuleHit]`.
- `RuleHit`: rule id, customer/account id, severity weight, evidence dict (the specific transactions and computed stats that triggered it).
- Thresholds in `config.py` (single source for all tunables).

### 4. `src/scoring.py` — Risk scoring
- Groups rule hits by customer, computes weighted score (rule weights × severity, sanctions match adds a large fixed boost), normalizes to 0–100.
- Emits one `Alert` per flagged customer with contributing hits; dedupe window prevents repeat alerts on identical evidence.

### 5. `src/network.py` — Network analysis
- Builds a directed counterparty graph (networkx) from transactions.
- Ring detection: weakly connected components filtered by fan-in/fan-out shape and minimum flow; flags member accounts.
- Exports interactive pyvis HTML per component for embedding in the UI.

### 6. `src/sar.py` — SAR narrative drafts
- Deterministic template-based narrative per alert: subject summary, activity period, typologies observed, dollar totals, supporting transaction list. Pure function of the alert evidence → fully unit-testable.

### 7. `src/database.py` — Case store (SQLite)
- Tables: `alerts`, `cases`, `case_notes`, `audit_log`, `dispositions`.
- Alert lifecycle: `new → in_review → escalated | closed_no_action`; every transition writes an audit row (who=analyst, when, from→to).

### 8. Streamlit app (`app.py` + `pages/`)
- **1_Dashboard** — KPIs (open alerts, avg risk score, alerts by typology, sanctions hits), trend charts.
- **2_Alert_Queue** — sortable/filterable triage table by risk score; click-through to case.
- **3_Case_Detail** — evidence trail, transaction list, SAR draft view/copy, disposition form, notes, audit history.
- **4_Network** — embedded pyvis graphs of detected rings.
- **5_Sanctions_Screening** — ad-hoc name screening form against the SDN list.

### 9. `src/evaluate.py` — Evaluation harness
- Joins alerts against `ground_truth.csv`; reports precision, recall, F1 per rule and overall; writes a markdown table included in the README.

## Error Handling
- OFAC download: network failure falls back to committed snapshot with a visible warning.
- Pipeline is idempotent: re-running rebuilds alerts but preserves analyst dispositions/notes (matched by alert fingerprint).
- All randomness behind one seed; tests never depend on network.

## Testing
- TDD with pytest: unit tests per module (generator determinism, each rule against crafted fixtures, sanctions matcher against known SDN entries and near-misses, scoring math, SAR templates, database lifecycle/audit).
- Smoke test: full pipeline on a small seed → expected alert counts.

## Deliverables
1. Working repo with tests passing, pushed to github.com/ayondey47/aml-sentinel.
2. README: problem statement, architecture diagram, screenshots, quickstart, **precision/recall table**.
3. `github_projects.md` updated (per standing rule: after every milestone).

## Related work in same effort
- Push `earnings-call-sentiment` (review, run tests, fix failures, push).
- Delete empty `aml-transaction-network` scaffold; record as superseded by AML Sentinel.
- Rewrite `github_projects.md` as living roadmap with problem statements and idea backlog.
