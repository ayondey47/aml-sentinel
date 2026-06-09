"""Shared data access for Streamlit pages."""
import json

import pandas as pd

from src import config
from src.database import fetch_alerts


def alerts_dataframe(db_path: str = config.DB_PATH) -> pd.DataFrame:
    rows = fetch_alerts(db_path)
    if not rows:
        return pd.DataFrame(columns=["fingerprint", "customer_id", "score",
                                     "rules", "sanctions_flag", "status",
                                     "created_at"])
    df = pd.DataFrame(rows)
    df["rules"] = df["rule_ids"].map(lambda s: ", ".join(json.loads(s)))
    df["sanctions_flag"] = df["sanctions"].map(lambda s: "OFAC" if s else "")
    return df[["fingerprint", "customer_id", "score", "rules",
               "sanctions_flag", "status", "created_at"]]
