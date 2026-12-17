"""The workflow: find due leads, draft, approve, send, write back."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime

from followup.config import Config
from followup.models import APPROVED, PENDING, SENDING, SENT, SKIPPED, Lead
from followup.rules import Decision, evaluate
from followup.sender import Sender, build_message
from followup.store import LeadStore
from followup.writer import DraftError, DraftWriter

log = logging.getLogger(__name__)

# Leads in these states already have a draft in progress (or were skipped by you).
_BUSY = {PENDING, APPROVED, SKIPPED, SENDING}


@dataclass
class Result:
    done: list[str] = field(default_factory=list)  # lead ids
    failed: dict[str, str] = field(default_factory=dict)  # lead id -> reason


class FollowUpService:
    def __init__(
        self,
        store: LeadStore,
        writer: DraftWriter,
        sender: Sender,
        cfg: Config,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.store, self.writer, self.sender, self.cfg = store, writer, sender, cfg
        self.today = today

    # --- reading -------------------------------------------------------------

    def overview(self) -> list[tuple[Lead, Decision]]:
        today = self.today()
        return [(lead, evaluate(lead, self.cfg.rules, today)) for lead in self.store.load()]

    def get(self, lead_id: str) -> Lead:
        for lead in self.store.load():
            if lead.id == lead_id:
                return lead
        raise KeyError(lead_id)

    # --- drafting ------------------------------------------------------------

    def _draft(self, lead: Lead, decision: Decision) -> None:
        draft = self.writer.write(lead, decision.followup_number, decision.days_since)
        lead.draft_subject, lead.draft_body = draft.subject, draft.body
        lead.draft_status, lead.error = PENDING, ""
        self.store.save(lead)

    def generate_drafts(self) -> Result:
        result = Result()
        for lead, decision in self.overview():
            if not decision.due or lead.draft_status in _BUSY:
                continue
            try:
                self._draft(lead, decision)
                result.done.append(lead.id)
            except DraftError as e:
                lead.error = str(e)
                self.store.save(lead)
                result.failed[lead.id] = str(e)
        return result

    def regenerate(self, lead_id: str) -> None:
        lead = self.get(lead_id)
        if lead.draft_status not in {PENDING, APPROVED}:
            raise ValueError("only a pending or approved draft can be rewritten")
        decision = evaluate(lead, self.cfg.rules, self.today())
        try:
            self._draft(lead, decision)
        except DraftError as e:
            lead.error = str(e)
            self.store.save(lead)
            raise

    # --- your decisions ------------------------------------------------------

    def approve(self, lead_id: str, subject: str | None = None, body: str | None = None) -> None:
        lead = self.get(lead_id)
        if lead.draft_status not in {PENDING, APPROVED}:
            raise ValueError(f"lead {lead_id} has no draft to approve")
        if subject is not None:
            lead.draft_subject = " ".join(subject.split())
        if body is not None:
            lead.draft_body = body.replace("\r\n", "\n").strip()
        if not lead.draft_subject or not lead.draft_body:
            raise ValueError("subject and body must not be empty")
        lead.draft_status = APPROVED
        self.store.save(lead)

    def skip(self, lead_id: str) -> None:
        lead = self.get(lead_id)
        lead.draft_status = SKIPPED
        self.store.save(lead)

    def unskip(self, lead_id: str) -> None:
        lead = self.get(lead_id)
        if lead.draft_status == SKIPPED:
            lead.draft_status = ""
            self.store.save(lead)

    # --- sending -------------------------------------------------------------

    def send_approved(self) -> Result:
        result = Result()
        for lead in self.store.load():
            if lead.draft_status != APPROVED:
                continue
            message = build_message(self.cfg, lead, lead.draft_subject, lead.draft_body)
            # Mark first: if the app dies mid-send, the lead stays "sending" and is
            # never sent twice by accident.
            lead.draft_status = SENDING
            self.store.save(lead)
            try:
                self.sender.send(message, lead)
            except Exception as e:  # noqa: BLE001 - any send failure keeps the draft for retry
                log.warning("Sending to %s failed: %s", lead.id, e)
                lead.draft_status, lead.error = APPROVED, f"send failed: {e}"
                self.store.save(lead)
                result.failed[lead.id] = str(e)
                continue
            lead.draft_status = SENT
            lead.last_contact = self.today().isoformat()
            lead.followups_sent += 1
            lead.last_message = lead.draft_body
            lead.sent_at = datetime.now().isoformat(timespec="minutes")
            lead.error = ""
            self.store.save(lead)
            result.done.append(lead.id)
        return result
