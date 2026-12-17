"""Which leads need a follow-up today, and why the others don't."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from followup.config import Rules
from followup.models import Lead

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class Decision:
    due: bool
    reason: str
    followup_number: int = 0  # 1 for the first follow-up
    days_since: int | None = None


def evaluate(lead: Lead, rules: Rules, today: date) -> Decision:
    status = lead.status.strip().lower()
    if status in rules.stop_statuses:
        return Decision(False, f"stopped ({status})")
    if status not in rules.follow_up_statuses:
        return Decision(False, f"status '{lead.status or '-'}' is not followed up")
    if not EMAIL_RE.match(lead.email.strip()):
        return Decision(False, "no valid email")
    sent = lead.followups_sent
    if sent >= rules.max_followups:
        return Decision(False, f"all {rules.max_followups} follow-ups sent")
    try:
        last = date.fromisoformat(lead.last_contact.strip())
    except ValueError:
        return Decision(False, "no valid last_contact date (use YYYY-MM-DD)")
    days = (today - last).days
    if days < 0:
        return Decision(False, "last_contact is in the future", sent + 1, days)
    wait = rules.wait_days[sent]
    if days < wait:
        left = wait - days
        return Decision(False, f"next follow-up in {left} day{'s' if left != 1 else ''}", sent + 1, days)
    return Decision(True, f"{days} days since last contact", sent + 1, days)
