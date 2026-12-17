"""Write data/leads.csv with fictional leads whose dates are relative to today.

Run again any time to reset the demo: python tools/make_demo_data.py
"""

from __future__ import annotations

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from followup.models import COLUMNS  # noqa: E402

# (id, name, email, company, role, language, status, days ago, follow-ups sent, notes, last message)
LEADS = [
    ("101", "Emma Collins", "emma@lumenhome.example", "Lumen Home", "Founder", "en", "demo done", 4, 0,
     "Saw the demo on Monday. Loved the Shopify order lookup. Worried her 3-person team has no time to set up a new tool before the holiday sale.", ""),
    ("102", "Daniel Price", "daniel@trailpack.example", "Trailpack Outdoor", "Head of Customer Service", "en", "proposal sent", 6, 1,
     "Got the proposal for 6 seats. Gets ~400 tickets a week, half are 'where is my order'. Needs to check the budget with the CFO.",
     "Hi Daniel, just checking you received the proposal for your 6 seats. Happy to walk your CFO through it. Alex"),
    ("103", "Ольга Смирнова", "olga@krasota-shop.example", "Krasota Shop", "Владелец", "ru", "contacted", 5, 0,
     "Интернет-магазин косметики. Клиенты пишут в Instagram и WhatsApp, ответы теряются. Попросила прислать информацию позже.", ""),
    ("104", "Liam Turner", "liam@brewbox.example", "BrewBox", "Operations Manager", "en", "contacted", 2, 0,
     "Replied to the cold email, asked how pricing works for part-time staff.", ""),
    ("105", "Алексей Волков", "a.volkov@gadgetpro.example", "GadgetPro", "Руководитель поддержки", "ru", "demo done", 12, 2,
     "Демо прошло хорошо, но сейчас переезжают на новый склад. Просил напомнить позже.",
     "Алексей, добрый день! Как проходит переезд склада? Если удобно, можем вернуться к Brightdesk после него. Алекс"),
    ("106", "Sophie Martin", "sophie@petnest.example", "PetNest", "CEO", "en", "won", 9, 1, "Signed up for the annual plan.", ""),
    ("107", "Noah Bennett", "noah@urbanthreads.example", "Urban Threads", "Customer Experience Lead", "en", "proposal sent", 3, 3,
     "Three follow-ups sent, no reply.", "Hi Noah, closing the loop for now. Alex"),
    ("108", "Mia Hughes", "not-an-email", "Fresh Crate", "Founder", "en", "contacted", 8, 0, "Email bounced, phone only.", ""),
    ("109", "Ethan Walker", "ethan@solarnest.example", "SolarNest", "COO", "en", "unsubscribed", 20, 1, "Asked not to be contacted.", ""),
    ("110", "Ava Reed", "ava@bloomandco.example", "Bloom & Co", "Support Manager", "en", "demo done", 1, 0,
     "Demo yesterday, very positive. Wants to try it with two agents first.", ""),
]


def main() -> None:
    today = date.today()
    path = ROOT / "data" / "leads.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for lid, name, email, company, role, lang, status, ago, sent, notes, last in LEADS:
            writer.writerow({
                "id": lid, "name": name, "email": email, "company": company, "role": role,
                "language": lang, "status": status,
                "last_contact": (today - timedelta(days=ago)).isoformat(),
                "followups_sent": sent, "notes": notes, "last_message": last,
            })
    print(f"Wrote {len(LEADS)} demo leads to {path}")


if __name__ == "__main__":
    main()
