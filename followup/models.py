"""A lead is one row of the sheet."""

from __future__ import annotations

from dataclasses import dataclass, field, fields

# Columns the assistant reads and writes. Any other columns in your sheet are kept as they are.
COLUMNS = [
    "id",
    "name",
    "email",
    "company",
    "role",
    "language",
    "status",
    "last_contact",
    "followups_sent",
    "notes",
    "draft_subject",
    "draft_body",
    "draft_status",
    "sent_at",
    "last_message",
    "error",
]

# Columns the assistant changes; everything else belongs to you.
WRITABLE = [
    "last_contact",
    "followups_sent",
    "draft_subject",
    "draft_body",
    "draft_status",
    "sent_at",
    "last_message",
    "error",
]

# draft_status values
PENDING = "pending"  # written by AI, waiting for you
APPROVED = "approved"  # you approved it, will be sent on the next send
SKIPPED = "skipped"  # you decided not to follow up now; clear the cell to re-enable
SENDING = "sending"  # being sent right now; if it stays here, check before resending
SENT = "sent"


@dataclass
class Lead:
    id: str
    name: str = ""
    email: str = ""
    company: str = ""
    role: str = ""
    language: str = "en"
    status: str = ""
    last_contact: str = ""
    followups_sent: int = 0
    notes: str = ""
    draft_subject: str = ""
    draft_body: str = ""
    draft_status: str = ""
    sent_at: str = ""
    last_message: str = ""
    error: str = ""
    row: int | None = None  # row number in Google Sheets
    extra: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_row(cls, data: dict[str, object], row: int | None = None) -> Lead:
        clean = {str(k).strip(): ("" if v is None else str(v)) for k, v in data.items() if k}
        known = {k: clean.get(k, "").strip() for k in COLUMNS}
        try:
            count = int(known["followups_sent"] or 0)
        except ValueError:
            count = 0
        return cls(
            id=known["id"],
            name=known["name"],
            email=known["email"],
            company=known["company"],
            role=known["role"],
            language=(known["language"] or "en").lower(),
            status=known["status"],
            last_contact=known["last_contact"],
            followups_sent=max(count, 0),
            notes=known["notes"],
            # Draft text keeps its line breaks.
            draft_subject=known["draft_subject"],
            draft_body=clean.get("draft_body", "").strip(),
            draft_status=known["draft_status"].lower(),
            sent_at=known["sent_at"],
            last_message=clean.get("last_message", "").strip(),
            error=known["error"],
            row=row,
            extra={k: v for k, v in clean.items() if k not in COLUMNS},
        )

    def to_row(self) -> dict[str, str]:
        out = {f.name: str(getattr(self, f.name)) for f in fields(self) if f.name in COLUMNS}
        out.update(self.extra)
        return out

    @property
    def first_name(self) -> str:
        return self.name.split()[0] if self.name.strip() else ""
