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
