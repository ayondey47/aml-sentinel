"""Fuse rule hits + sanctions screening into scored, deduplicatable alerts."""
import hashlib
import json
from dataclasses import dataclass, field

from src import config
from src.rules import RuleHit


@dataclass
class Alert:
    customer_id: str
    score: float
    rule_ids: list
    evidence: dict = field(default_factory=dict)
    sanctions: dict | None = None

    @property
    def fingerprint(self) -> str:
        payload = json.dumps([self.customer_id, sorted(self.rule_ids),
                              self.evidence], sort_keys=True, default=str)
        return hashlib.sha1(payload.encode()).hexdigest()[:16]


def build_alerts(hits: list[RuleHit], sanctions_hits: dict) -> list[Alert]:
    by_customer: dict[str, list[RuleHit]] = {}
    for h in hits:
        by_customer.setdefault(h.customer_id, []).append(h)
    for cid, sanc in sanctions_hits.items():
        # review-level fuzzy hits attach to existing alerts only;
        # confirmed matches alert on their own
        if sanc["level"] == "match":
            by_customer.setdefault(cid, [])

    alerts = []
    for cid, chits in by_customer.items():
        # compound risk: 1 - prod(1 - w*s), scaled to 100
        miss = 1.0
        for h in chits:
            miss *= 1 - config.RULE_WEIGHTS[h.rule_id] * h.severity
        score = 100 * (1 - miss)
        rule_ids = sorted({h.rule_id for h in chits})
        sanc = sanctions_hits.get(cid)
        if sanc and sanc["level"] == "match":
            score += config.SANCTIONS_BOOST
            if not rule_ids:
                rule_ids = ["sanctions_match"]
        evidence = {h.rule_id: h.evidence for h in chits}
        alerts.append(Alert(cid, round(min(100.0, score), 1), rule_ids,
                            evidence, sanc))
    return sorted(alerts, key=lambda a: -a.score)
