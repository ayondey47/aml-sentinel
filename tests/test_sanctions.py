import pandas as pd
import pytest

from src import config
from src.sanctions import load_sdn, normalize_name, screen_customers, screen_name


@pytest.fixture(scope="module")
def sdn():
    return load_sdn()


def test_normalize_name():
    assert normalize_name("AL-ZAYDI, Shibl Muhsin 'Ubayd") == "al zaydi shibl muhsin ubayd"
    assert normalize_name("  Smith,   John ") == "smith john"

def test_load_sdn_snapshot(sdn):
    assert {"sdn_id", "name", "sdn_type", "norm_name"} <= set(sdn.columns)
    assert len(sdn) > 5000
    assert (sdn["sdn_type"].str.lower() == "individual").any()

def test_aliases_merged(sdn):
    assert sdn["is_alias"].any()

def test_screen_exact_sdn_name_matches(sdn):
    target = sdn[sdn["sdn_type"].str.lower() == "individual"].iloc[0]["name"]
    matches = screen_name(target, sdn)
    assert matches and matches[0]["score"] >= config.MATCH_THRESHOLD

def test_screen_near_miss_variant(sdn):
    individuals = sdn[sdn["sdn_type"].str.lower() == "individual"]
    target = individuals[individuals["norm_name"].str.len() > 15].iloc[0]["name"]
    variant = target.replace(",", "").lower().replace("a", "e", 1)
    matches = screen_name(variant, sdn)
    assert matches and matches[0]["score"] >= config.REVIEW_THRESHOLD

def test_screen_clean_name_no_match(sdn):
    assert screen_name("Zzyzx Quobblefrump", sdn) == []

def test_screen_customers_returns_dict(sdn):
    individual = sdn[sdn["sdn_type"].str.lower() == "individual"].iloc[0]["name"]
    customers = pd.DataFrame([
        {"customer_id": "C0001", "name": "Zzyzx Quobblefrump"},
        {"customer_id": "C0002", "name": individual},
    ])
    hits = screen_customers(customers, sdn)
    assert "C0002" in hits and "C0001" not in hits
