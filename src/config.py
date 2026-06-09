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
FAN_MIN_INFLOW_USD = 8000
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

# Customer names planted as near-misses of real SDN entries (verified against
# the committed snapshot in data/ofac/).
SDN_SEED_NAMES = [
    "Mohammad Reza Naqdi",
    "Abdul Rahman Yasin",
    "Ri Won Ho",
    "Tareck El Aissami",
]
