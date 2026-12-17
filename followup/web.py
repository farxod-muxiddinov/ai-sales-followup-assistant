"""A small local review page: read, edit, approve or skip each draft, then send."""

from __future__ import annotations

import secrets

from flask import Flask, abort, flash, redirect, render_template_string, request, session, url_for

from followup.models import APPROVED, PENDING, SENDING, SKIPPED
from followup.service import FollowUpService
from followup.writer import DraftError

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Follow-up review · {{ company }}</title>
<style>
  :root { --ink:#1d2433; --muted:#667085; --line:#e4e7ec; --bg:#f6f7f9; --brand:#3b5bdb; --ok:#12805c; --warn:#b54708; }
  * { box-sizing:border-box; }
  body { margin:0; font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; color:var(--ink); background:var(--bg); }
  header { background:#fff; border-bottom:1px solid var(--line); padding:18px 32px; display:flex; align-items:center; gap:24px; }
  header h1 { font-size:19px; margin:0; }
  header .sub { color:var(--muted); font-size:13px; }
  header form { margin-left:auto; display:flex; gap:10px; }
  main { max-width:1180px; margin:0 auto; padding:24px 32px 48px; }
  .stats { display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:24px; }
  .stat { background:#fff; border:1px solid var(--line); border-radius:10px; padding:12px 16px; }
  .stat b { display:block; font-size:24px; }
  .stat span { color:var(--muted); font-size:13px; }
  h2 { font-size:16px; margin:28px 0 12px; }
  .card { background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin-bottom:14px; display:grid; grid-template-columns:260px 1fr; gap:20px; }
  .card.approved { border-color:#9fd7bf; box-shadow:inset 4px 0 0 var(--ok); }
  .lead b { font-size:15px; }
  .lead div { color:var(--muted); font-size:13px; }
  .lead .notes { margin-top:8px; color:var(--ink); background:#f9fafb; border-radius:8px; padding:8px 10px; font-size:13px; }
  .pill { display:inline-block; font-size:12px; padding:1px 8px; border-radius:99px; background:#eef2ff; color:var(--brand); margin-top:6px; }
  .pill.approved { background:#e7f6ef; color:var(--ok); }
  input[type=text], textarea { width:100%; border:1px solid var(--line); border-radius:8px; padding:8px 10px; font:inherit; color:inherit; }
  textarea { min-height:250px; resize:vertical; }
  .row { display:flex; gap:8px; margin-top:10px; }
  button { font:inherit; font-size:14px; border-radius:8px; padding:7px 14px; border:1px solid var(--line); background:#fff; cursor:pointer; }
  button.primary { background:var(--brand); border-color:var(--brand); color:#fff; }
  button.ok { background:var(--ok); border-color:var(--ok); color:#fff; }
  .flash { background:#fff; border:1px solid var(--line); border-left:4px solid var(--brand); border-radius:8px; padding:10px 14px; margin-bottom:10px; }
  .flash.error { border-left-color:var(--warn); }
  table { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); border-radius:12px; overflow:hidden; font-size:14px; }
  th, td { text-align:left; padding:9px 12px; border-bottom:1px solid var(--line); }
  th { background:#f9fafb; color:var(--muted); font-weight:600; font-size:13px; }
  .due { color:var(--ok); font-weight:600; }
  .err { color:var(--warn); font-size:13px; }
  .empty { color:var(--muted); background:#fff; border:1px dashed var(--line); border-radius:12px; padding:22px; text-align:center; }
</style></head>
<body>
<header>
  <div><h1>Follow-up review</h1><div class="sub">{{ sender }} · {{ company }} · nothing is sent without your approval</div></div>
  <form method="post" action="{{ url_for('generate') }}">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <button class="primary">Write drafts for due leads ({{ stats.due }})</button>
  </form>
  <form method="post" action="{{ url_for('send') }}">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <button class="ok" {% if not stats.approved %}disabled{% endif %}>Send approved ({{ stats.approved }})</button>
  </form>
</header>
<main>
  {% for cat, msg in get_flashed_messages(with_categories=true) %}<div class="flash {{ cat }}">{{ msg }}</div>{% endfor %}
  <div class="stats">
    <div class="stat"><b>{{ stats.leads }}</b><span>leads</span></div>
    <div class="stat"><b>{{ stats.due }}</b><span>due for a follow-up</span></div>
    <div class="stat"><b>{{ stats.pending }}</b><span>drafts to review</span></div>
    <div class="stat"><b>{{ stats.approved }}</b><span>approved, not sent</span></div>
    <div class="stat"><b>{{ stats.sent }}</b><span>follow-ups sent</span></div>
  </div>

  <h2>Drafts</h2>
  {% for lead, d in drafts %}
  <div class="card {{ lead.draft_status }}">
    <div class="lead">
      <b>{{ lead.name }}</b>
      <div>{{ lead.role }}{% if lead.role and lead.company %}, {% endif %}{{ lead.company }}</div>
      <div>{{ lead.email }} · {{ lead.language|upper }}</div>
      <div>Status: {{ lead.status }} · follow-up #{{ d.followup_number }}{% if d.days_since is not none %} · {{ d.days_since }} days since contact{% endif %}</div>
      {% if lead.notes %}<div class="notes">{{ lead.notes }}</div>{% endif %}
      <span class="pill {{ lead.draft_status }}">{{ 'approved' if lead.draft_status == 'approved' else 'needs review' }}</span>
      {% if lead.error %}<div class="err">{{ lead.error }}</div>{% endif %}
    </div>
    <form method="post" action="{{ url_for('approve', lead_id=lead.id) }}">
      <input type="hidden" name="csrf" value="{{ csrf }}">
      <input type="text" name="subject" value="{{ lead.draft_subject }}" aria-label="Subject">
      <textarea name="body" aria-label="Body" style="margin-top:8px">{{ lead.draft_body }}</textarea>
      <div class="row">
        <button class="ok">{{ 'Save changes' if lead.draft_status == 'approved' else 'Approve' }}</button>
        <button formaction="{{ url_for('regenerate', lead_id=lead.id) }}">Rewrite with AI</button>
        <button formaction="{{ url_for('skip', lead_id=lead.id) }}">Skip this lead</button>
      </div>
    </form>
  </div>
  {% else %}
  <div class="empty">No drafts waiting. Press "Write drafts for due leads" to create them.</div>
  {% endfor %}

  <h2>All leads</h2>
  <table>
    <tr><th>Lead</th><th>Company</th><th>Status</th><th>Last contact</th><th>Follow-ups</th><th>Next step</th></tr>
    {% for lead, d in rows %}
    <tr>
      <td>{{ lead.name }}</td><td>{{ lead.company }}</td><td>{{ lead.status }}</td>
      <td>{{ lead.last_contact }}</td><td>{{ lead.followups_sent }}</td>
      <td>
        {% if lead.draft_status == 'skipped' %}skipped
          <form method="post" action="{{ url_for('unskip', lead_id=lead.id) }}" style="display:inline">
            <input type="hidden" name="csrf" value="{{ csrf }}"><button style="padding:1px 8px;font-size:12px">undo</button>
          </form>
        {% elif lead.draft_status in ('pending', 'approved') %}draft {{ lead.draft_status }}
        {% elif lead.draft_status == 'sending' %}<span class="err">sending was interrupted, check before resending</span>
        {% elif d.due %}<span class="due">due now</span>
        {% else %}{{ d.reason }}{% endif %}
        {% if lead.error and lead.draft_status not in ('pending', 'approved') %}<div class="err">{{ lead.error }}</div>{% endif %}
      </td>
    </tr>
    {% endfor %}
  </table>
</main>
</body></html>"""


def create_app(service: FollowUpService, secret_key: str | None = None) -> Flask:
    app = Flask(__name__)
    app.secret_key = secret_key or secrets.token_hex(32)
    # Answer only to localhost names: a web page on another site that points its own
    # domain at 127.0.0.1 (DNS rebinding) gets a 400 instead of this page.
    app.config["TRUSTED_HOSTS"] = ["localhost", "127.0.0.1"]

    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
                abort(400, "Invalid form token, reload the page.")

    @app.get("/")
    def index():
        overview = service.overview()
        drafts = [(lead, d) for lead, d in overview if lead.draft_status in {PENDING, APPROVED}]
        stats = {
            "leads": len(overview),
            "due": sum(1 for lead, d in overview if d.due and lead.draft_status not in {PENDING, APPROVED, SKIPPED, SENDING}),
            "pending": sum(1 for lead, _ in overview if lead.draft_status == PENDING),
            "approved": sum(1 for lead, _ in overview if lead.draft_status == APPROVED),
            "sent": sum(lead.followups_sent for lead, _ in overview),
        }
        return render_template_string(
            PAGE,
            drafts=drafts,
            rows=overview,
            stats=stats,
            csrf=csrf_token(),
            sender=service.cfg.sender.name,
            company=service.cfg.sender.company,
        )

    @app.post("/generate")
    def generate():
        result = service.generate_drafts()
        if result.done:
            flash(f"{len(result.done)} new draft(s) ready for review.")
        elif not result.failed:
            flash("No leads are due for a follow-up right now.")
        for lead_id, reason in result.failed.items():
            flash(f"Could not draft for {lead_id}: {reason}", "error")
        return redirect(url_for("index"))

    @app.post("/lead/<lead_id>/approve")
    def approve(lead_id: str):
        try:
            service.approve(lead_id, request.form.get("subject"), request.form.get("body"))
            flash("Approved. It will go out when you press Send approved.")
        except (KeyError, ValueError) as e:
            flash(f"Not approved: {e}", "error")
        return redirect(url_for("index"))

    @app.post("/lead/<lead_id>/regenerate")
    def regenerate(lead_id: str):
        try:
            service.regenerate(lead_id)
            flash("Draft rewritten.")
        except (KeyError, ValueError, DraftError) as e:
            flash(f"Could not rewrite: {e}", "error")
        return redirect(url_for("index"))

    @app.post("/lead/<lead_id>/skip")
    def skip(lead_id: str):
        try:
            service.skip(lead_id)
            flash("Skipped. Undo it in the table below.")
        except KeyError:
            flash("Lead not found.", "error")
        return redirect(url_for("index"))

    @app.post("/lead/<lead_id>/unskip")
    def unskip(lead_id: str):
        try:
            service.unskip(lead_id)
        except KeyError:
            flash("Lead not found.", "error")
        return redirect(url_for("index"))

    @app.post("/send")
    def send():
        result = service.send_approved()
        if result.done:
            flash(f"Sent {len(result.done)} email(s); the sheet is updated.")
        for lead_id, reason in result.failed.items():
            flash(f"Sending to {lead_id} failed, the draft is kept: {reason}", "error")
        return redirect(url_for("index"))

    return app


__all__ = ["create_app"]
