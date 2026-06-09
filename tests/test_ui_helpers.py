from src.database import init_db, save_alerts
from src.rules import RuleHit
from src.scoring import build_alerts
from src.ui_helpers import alerts_dataframe


def test_alerts_dataframe_parses_json_columns(tmp_path):
    p = str(tmp_path / "t.db")
    init_db(p)
    save_alerts(build_alerts(
        [RuleHit("structuring", "C0001", 1.0, {"txn_count": 5})], {}), p)
    df = alerts_dataframe(p)
    assert df.iloc[0]["rules"] == "structuring"
    assert df.iloc[0]["sanctions_flag"] == ""

def test_alerts_dataframe_empty_db(tmp_path):
    p = str(tmp_path / "e.db")
    init_db(p)
    assert alerts_dataframe(p).empty
