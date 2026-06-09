"""Deterministic template-based SAR narrative drafts."""
from src.scoring import Alert

RULE_DESCRIPTIONS = {
    "structuring": ("repeated cash deposits just below the $10,000 currency "
                    "transaction reporting threshold"),
    "rapid_layering": ("rapid movement of incoming funds to third parties, "
                       "consistent with layering"),
    "fan_in_fan_out": ("receipt of funds from numerous unrelated senders "
                       "followed by consolidation and outbound transfer, "
                       "consistent with funnel/mule activity"),
    "high_risk_geo": "transactions involving FATF high-risk jurisdictions",
    "dormant_activation": ("sudden high-value activity following an extended "
                           "dormant period"),
    "round_amounts": "a pattern of repeated, implausibly round transfer amounts",
    "sanctions_match": "a potential OFAC SDN list match on the customer name",
}


def draft_narrative(alert: Alert, customer: dict) -> str:
    lines = [
        f"SUSPICIOUS ACTIVITY REPORT — DRAFT (alert {alert.fingerprint})",
        "",
        f"Subject: {customer['name']} (customer {alert.customer_id}), "
        f"{customer.get('segment', 'unknown')} account opened "
        f"{customer.get('opened_date', 'unknown')}, country {customer.get('country', '??')}.",
        "",
        f"Composite risk score: {alert.score}/100.",
        "",
        "Summary of suspicious activity:",
    ]
    for rid in alert.rule_ids:
        ev = alert.evidence.get(rid, {})
        desc = RULE_DESCRIPTIONS.get(rid, rid)
        detail = []
        if "txn_count" in ev:
            detail.append(f"{ev['txn_count']} transactions")
        if "total_usd" in ev:
            detail.append(f"totaling ${ev['total_usd']:,.2f}")
        if "cycles" in ev:
            detail.append(f"{ev['cycles']} in/out cycles")
        if "unique_senders" in ev:
            detail.append(f"{ev['unique_senders']} distinct senders")
        if "countries" in ev:
            detail.append("jurisdictions: " + ", ".join(ev["countries"]))
        suffix = f" ({'; '.join(detail)})" if detail else ""
        lines.append(f"  - The subject exhibited {desc}{suffix}.")
    if alert.sanctions:
        lines += ["", f"OFAC screening: the customer name returned a "
                      f"{alert.sanctions['level']} ({alert.sanctions['score']}) "
                      f"against SDN entry '{alert.sanctions['sdn_name']}'."]
    lines += ["", "Supporting transaction identifiers are retained in the "
                  "case evidence record. This narrative is a system-generated "
                  "draft and requires analyst review before filing."]
    return "\n".join(lines)
