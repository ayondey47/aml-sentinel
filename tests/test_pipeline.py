from pathlib import Path

from src.database import fetch_alerts
from src.pipeline import run_pipeline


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
