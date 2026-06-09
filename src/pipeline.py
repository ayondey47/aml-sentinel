"""Batch pipeline: generate -> detect -> screen -> score -> persist."""
import argparse
from pathlib import Path

from src import config
from src.database import init_db, save_alerts
from src.generator import generate
from src.network import build_graph, detect_rings, export_ring_html
from src.rules import run_all_rules
from src.sanctions import load_sdn, refresh_snapshot, screen_customers
from src.scoring import build_alerts


def run_pipeline(seed: int = config.SEED, db_path: str = config.DB_PATH,
                 network_dir: str = config.NETWORK_DIR,
                 refresh_ofac: bool = True) -> dict:
    customers, txns, truth = generate(seed)
    out = Path(config.GENERATED_DIR)
    out.mkdir(parents=True, exist_ok=True)
    customers.to_csv(out / "customers.csv", index=False)
    txns.to_csv(out / "transactions.csv", index=False)
    truth.to_csv(out / "ground_truth.csv", index=False)

    if refresh_ofac and not refresh_snapshot():
        print("WARN: OFAC download failed; using committed snapshot")
    sdn = load_sdn()

    hits = run_all_rules(txns, customers)
    sanctions_hits = screen_customers(customers, sdn)
    alerts = build_alerts(hits, sanctions_hits)

    g = build_graph(txns)
    rings = detect_rings(g)
    Path(network_dir).mkdir(parents=True, exist_ok=True)
    for i, ring in enumerate(rings):
        export_ring_html(g, ring, Path(network_dir) / f"ring_{i}.html")

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    init_db(db_path)
    save_alerts(alerts, db_path)
    summary = {"alerts": len(alerts), "rule_hits": len(hits),
               "sanctions_hits": len(sanctions_hits), "rings": len(rings)}
    print(summary)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.SEED)
    ap.add_argument("--no-refresh", action="store_true",
                    help="skip OFAC re-download, use committed snapshot")
    args = ap.parse_args()
    run_pipeline(seed=args.seed, refresh_ofac=not args.no_refresh)


if __name__ == "__main__":
    main()
