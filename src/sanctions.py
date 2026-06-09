"""OFAC SDN list loading, normalization, and fuzzy screening."""
import re
from pathlib import Path

import pandas as pd
import requests
from rapidfuzz import fuzz, process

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
