"""Precision/recall of each rule against generator ground truth."""
import argparse

import pandas as pd

from src import config
from src.generator import generate
from src.rules import run_all_rules


def score_rules(flagged: dict[str, set], truth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    all_flagged = set().union(*flagged.values()) if flagged else set()
    all_truth = set(truth["customer_id"])
    for rule in sorted(set(flagged) | set(truth["typology"])):
        pred = flagged.get(rule, set())
        actual = set(truth[truth["typology"] == rule]["customer_id"])
        tp = len(pred & actual)
        precision = tp / len(pred) if pred else 0.0
        recall = tp / len(actual) if actual else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        rows.append({"rule": rule, "planted": len(actual), "flagged": len(pred),
                     "precision": round(precision, 3), "recall": round(recall, 3),
                     "f1": round(f1, 3)})
    tp_all = len(all_flagged & all_truth)
    rows.append({"rule": "OVERALL", "planted": len(all_truth),
                 "flagged": len(all_flagged),
                 "precision": round(tp_all / len(all_flagged), 3) if all_flagged else 0.0,
                 "recall": round(tp_all / len(all_truth), 3) if all_truth else 0.0,
                 "f1": 0.0})
    df = pd.DataFrame(rows)
    ov = df[df["rule"] == "OVERALL"].index
    p, r = df.loc[ov, "precision"].iloc[0], df.loc[ov, "recall"].iloc[0]
    df.loc[ov, "f1"] = round(2 * p * r / (p + r), 3) if p + r else 0.0
    return df


def to_markdown(metrics: pd.DataFrame) -> str:
    header = "| Rule | Planted | Flagged | Precision | Recall | F1 |"
    sep = "|---|---|---|---|---|---|"
    lines = [header, sep]
    for _, r in metrics.iterrows():
        lines.append(f"| {r['rule']} | {r['planted']} | {r['flagged']} "
                     f"| {r['precision']} | {r['recall']} | {r['f1']} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=config.SEED)
    args = ap.parse_args()
    customers, txns, truth = generate(args.seed)
    hits = run_all_rules(txns, customers)
    flagged: dict[str, set] = {}
    for h in hits:
        flagged.setdefault(h.rule_id, set()).add(h.customer_id)
    print(to_markdown(score_rules(flagged, truth)))


if __name__ == "__main__":
    main()
