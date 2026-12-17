"""Send approved emails: over SMTP, or into an outbox folder for demos."""

from __future__ import annotations

import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path
from typing import Protocol

from followup.config import Config
from followup.models import Lead


class Sender(Protocol):
    def send(self, message: EmailMessage, lead: Lead) -> None: ...


def build_message(cfg: Config, lead: Lead, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((cfg.sender.name, cfg.sender.email))
    msg["To"] = formataddr((lead.name, lead.email.strip()))
    # Collapsing whitespace removes line breaks, so a subject can never add extra headers.
    msg["Subject"] = " ".join(subject.split())
    msg["Message-ID"] = make_msgid(domain=cfg.sender.email.rsplit("@", 1)[-1])
    msg.set_content(body)
    return msg


class OutboxSender:
    """Writes each email to outbox/ as an .eml file you can open in any mail app."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def send(self, message: EmailMessage, lead: Lead) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_id = "".join(c for c in lead.id if c.isalnum() or c in "-_") or "lead"
        (self.directory / f"{stamp}_{safe_id}.eml").write_bytes(bytes(message))


class SmtpSender:
    """Gmail, Outlook or any SMTP server (use an app password, not your main password)."""

    def __init__(self, host: str, port: int, user: str, password: str) -> None:
        self.host, self.port, self.user, self.password = host, port, user, password

    def send(self, message: EmailMessage, lead: Lead) -> None:
        # Verify the server certificate, so the password is never sent to an impostor.
        ctx = ssl.create_default_context()
        if self.port == 465:
            with smtplib.SMTP_SSL(self.host, self.port, context=ctx, timeout=30) as smtp:
                smtp.login(self.user, self.password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(self.host, self.port, timeout=30) as smtp:
                smtp.starttls(context=ctx)
                smtp.login(self.user, self.password)
                smtp.send_message(message)
