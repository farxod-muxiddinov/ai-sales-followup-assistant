# AI Sales Follow-up Assistant

![Cover](docs/cover.png)

Most deals are lost because nobody follows up. This tool reads your leads from a **Google Sheet**, finds the ones that need a follow-up today, has **Claude** write a personal email for each one, and sends **only the emails you approve**. Then it writes the result back to the sheet.

- **Rules you control:** follow up "contacted / demo done / proposal sent" leads after 3, 5 and 10 days; never write to won, lost or unsubscribed leads; stop after 3 follow-ups.
- **Personal, not template-like:** every draft uses the lead's own notes ("worried about setup before the holiday sale") and does not repeat the previous message.
- **No invented facts:** the AI may only use the facts in `config.toml`. Each draft is checked automatically: no placeholders like `[Name]`, no links other than yours, no over-long emails. A bad draft is rewritten once, then reported.
- **Human approval:** a review page where you edit, rewrite or skip each draft. Nothing is sent without your OK.
- **Safe sending:** the lead is marked `sending` before the email goes out, so a crash can never send it twice. A failed send keeps the draft and records the error.
- **English and Russian** (and Uzbek): each lead has a `language` column.

## Screenshots

**Review page:** the approved draft (green) goes out on "Send approved"; the others wait for review.

![Review page](docs/review.png)

**All leads:** the next step for every lead, with the reason when no follow-up is due.

![Leads table](docs/leads.png)

## How it works

```
Google Sheet / CSV ──► rules.py ──► writer.py (Claude) ──► review page ──► sender.py ──► sheet updated
  leads, notes         who is due    personal draft +       approve / edit    SMTP or      status, date,
                       today         safety checks          rewrite / skip    outbox       sent text
```

| File | What it does |
|---|---|
| `followup/rules.py` | Decides who is due, and explains why the others are not |
| `followup/writer.py` | Claude structured output (`subject`, `body`) + checks against invented links and placeholders |
| `followup/service.py` | The workflow: draft → approve → send → write back |
| `followup/store.py` | Google Sheets (service account, RAW writes only) or CSV |
| `followup/sender.py` | SMTP (Gmail, Outlook, any server) or an `outbox/` folder for demos |
| `followup/web.py` | Local review page (Flask, CSRF-protected, bound to 127.0.0.1) |
| `config.toml` | Your sender details, product facts, follow-up rules and tone |

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add ANTHROPIC_API_KEY (or run `ant auth login`)
python tools/make_demo_data.py  # 10 fictional leads, English + Russian

python -m followup status       # every lead and its next step
python -m followup web          # review page at http://127.0.0.1:5000
```

Without the page:

```bash
python -m followup draft        # AI drafts for leads that are due
python -m followup review       # approve / skip in the terminal
python -m followup send         # send approved drafts, update the sheet
```

By default emails go to `outbox/` as `.eml` files, so you can try everything without sending real mail. Set `SEND_MODE=smtp` and the SMTP settings in `.env` to send for real.

### Google Sheets

1. Create a service account in Google Cloud, enable the Sheets API and download its JSON key.
2. Share your sheet with the service account's email.
3. In `.env`: `LEADS_BACKEND=sheets`, `GOOGLE_SHEET_ID=...`, `GOOGLE_CREDENTIALS_FILE=service-account.json`.

The sheet needs `id`, `name`, `email`, `status`, `last_contact` (YYYY-MM-DD) and ideally `notes` and `language`. The assistant adds its own columns (`draft_subject`, `draft_body`, `draft_status`, ...) and never touches yours. You can also approve straight in the sheet: set `draft_status` to `approved`, then run `send`.

## Tests

```bash
pytest -q    # 16 tests, no network and no real emails
```

They cover the rules, both stores (including a fake Google worksheet), the draft checks and retry, header injection in subjects, the full draft → approve → send flow, failed and interrupted sends, the review page (CSRF, HTML escaping, localhost-only Host check), certificate checks on SMTP and the link allowlist.

## Cost

With `claude-haiku-5-5` a draft costs a fraction of a cent. The system prompt (product facts and rules) is cached, so every lead after the first is cheaper. Set `CLAUDE_MODEL` in `.env` to use a stronger model.

---

The company, product and leads in the demo are fictional.
