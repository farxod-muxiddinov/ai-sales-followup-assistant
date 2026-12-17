"""Command line: python -m followup [status|draft|review|send|web]."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from followup.config import load_config
from followup.models import APPROVED, PENDING
from followup.sender import OutboxSender, SmtpSender
from followup.service import FollowUpService
from followup.store import CsvStore, SheetsStore, open_worksheet
from followup.writer import DraftWriter

ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def build_service() -> FollowUpService:
    load_dotenv(ROOT / ".env")
    cfg = load_config(Path(_env("FOLLOWUP_CONFIG", str(ROOT / "config.toml"))))

    if _env("LEADS_BACKEND", "csv") == "sheets":
        ws = open_worksheet(_env("GOOGLE_SHEET_ID"), _env("GOOGLE_CREDENTIALS_FILE"), _env("GOOGLE_WORKSHEET"))
        store = SheetsStore(ws)
    else:
        store = CsvStore(Path(_env("LEADS_CSV", str(ROOT / "data" / "leads.csv"))))

    if _env("SEND_MODE", "outbox") == "smtp":
        sender = SmtpSender(_env("SMTP_HOST"), int(_env("SMTP_PORT", "587")), _env("SMTP_USER"), _env("SMTP_PASSWORD"))
    else:
        sender = OutboxSender(Path(_env("OUTBOX_DIR", str(ROOT / "outbox"))))

    writer = DraftWriter(cfg, model=_env("CLAUDE_MODEL", "claude-opus-5-5"), effort=_env("CLAUDE_EFFORT", "low"))
    return FollowUpService(store, writer, sender, cfg)


def cmd_status(svc: FollowUpService) -> None:
    for lead, d in svc.overview():
        state = lead.draft_status or ("DUE" if d.due else "")
        print(f"{lead.id:>4}  {lead.name:<22} {lead.status:<14} {state:<9} {d.reason}")


def cmd_draft(svc: FollowUpService) -> None:
    result = svc.generate_drafts()
    print(f"{len(result.done)} draft(s) written.")
    for lead_id, reason in result.failed.items():
        print(f"  {lead_id}: {reason}")


def cmd_review(svc: FollowUpService) -> None:
    drafts = [lead for lead, _ in svc.overview() if lead.draft_status == PENDING]
    if not drafts:
        print("No drafts to review.")
        return
    for lead in drafts:
        print("\n" + "=" * 70)
        print(f"To: {lead.name} <{lead.email}>   ({lead.company}, {lead.status})")
        print(f"Subject: {lead.draft_subject}\n\n{lead.draft_body}")
        answer = input("\n[a]pprove / [s]kip / [l]ater / [q]uit: ").strip().lower()
        if answer == "a":
            svc.approve(lead.id)
        elif answer == "s":
            svc.skip(lead.id)
        elif answer == "q":
            break
    approved = sum(1 for lead, _ in svc.overview() if lead.draft_status == APPROVED)
    print(f"\n{approved} approved. Run 'python -m followup send' to send them.")


def cmd_send(svc: FollowUpService) -> None:
    result = svc.send_approved()
    print(f"Sent {len(result.done)} email(s).")
    for lead_id, reason in result.failed.items():
        print(f"  {lead_id} failed: {reason}")


def cmd_web(svc: FollowUpService, port: int) -> None:
    from followup.web import create_app

    # Only on this computer: the page can send emails, so it is not exposed to the network.
    create_app(svc).run(host="127.0.0.1", port=port, debug=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="followup", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="show every lead and its next step")
    sub.add_parser("draft", help="write AI drafts for leads that are due")
    sub.add_parser("review", help="approve or skip drafts in the terminal")
    sub.add_parser("send", help="send approved drafts and update the sheet")
    web = sub.add_parser("web", help="open the review page")
    web.add_argument("--port", type=int, default=5000)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    svc = build_service()
    if args.cmd == "web":
        cmd_web(svc, args.port)
    else:
        {"status": cmd_status, "draft": cmd_draft, "review": cmd_review, "send": cmd_send}[args.cmd](svc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
