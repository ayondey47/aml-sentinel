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
