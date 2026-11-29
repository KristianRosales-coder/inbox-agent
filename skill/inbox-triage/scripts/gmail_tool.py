#!/usr/bin/env python3
"""Gmail helper for the inbox-triage skill.

The AI agent does the thinking; this script only talks to Gmail.
It can read unread mail, create reply drafts and add a label. It never sends or deletes email.

Commands:
  check                      verify packages and credentials
  auth [--reset]             sign in to Google (opens a browser once)
  fetch [--max N] [--days D] print unread emails as JSON
  draft --id ID              create a reply draft; reply text is read from stdin
  label --id ID [ID ...]     add the AI-Triaged label
  log-lead --name ... [...]  append a lead to a CSV file
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import os
import re
import sys
from datetime import datetime
from email.mime.text import MIMEText
from email.utils import parseaddr
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("INBOX_TRIAGE_DIR") or Path.home() / ".inbox-triage").expanduser()
CREDS_PATH = CONFIG_DIR / "credentials.json"
TOKEN_PATH = CONFIG_DIR / "token.json"
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",   # read mail + add labels
    "https://www.googleapis.com/auth/gmail.compose",  # create drafts
]
LABEL_NAME = "AI-Triaged"
PIP_CMD = "pip install google-api-python-client google-auth-oauthlib"
MAX_BODY_CHARS = 4000


def fail(msg: str, code: int = 1) -> None:
    print(json.dumps({"error": msg}), file=sys.stderr)
    sys.exit(code)


def missing_packages() -> list[str]:
    missing = []
    for mod, pkg in (("googleapiclient", "google-api-python-client"), ("google_auth_oauthlib", "google-auth-oauthlib")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    return missing


# ------------------------------------------------------------------ auth
def get_service(interactive: bool = True):
    if missing_packages():
        fail(f"Missing packages. Run: {PIP_CMD}")
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES) if TOKEN_PATH.exists() else None
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None
    if not creds or not creds.valid:
        if not CREDS_PATH.exists():
            fail(f"credentials.json not found at {CREDS_PATH}. See references/gmail-setup.md.")
        if not interactive:
            fail("Not signed in. Run: python scripts/gmail_tool.py auth")
        creds = InstalledAppFlow.from_client_secrets_file(str(CREDS_PATH), SCOPES).run_local_server(port=0)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


# ------------------------------------------------------------- helpers
def _decode(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def _strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def extract_body(payload: dict) -> str:
    """Prefer text/plain; fall back to text/html with tags removed."""
    plain, rich = [], []

    def walk(part: dict) -> None:
        mime, data = part.get("mimeType", ""), part.get("body", {}).get("data")
        if data and mime == "text/plain":
            plain.append(_decode(data))
        elif data and mime == "text/html":
            rich.append(_strip_html(_decode(data)))
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)
    text = "\n".join(plain) if plain else "\n".join(rich)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text[:MAX_BODY_CHARS] + (" …[truncated]" if len(text) > MAX_BODY_CHARS else "")


def build_reply(to: str, subject: str, body: str, message_id_header: str = "") -> MIMEText:
    msg = MIMEText(body, "plain", "utf-8")
    msg["To"] = to
    msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    if message_id_header:
        msg["In-Reply-To"] = message_id_header
        msg["References"] = message_id_header
    return msg


def ensure_label(service) -> str:
    for label in service.users().labels().list(userId="me").execute().get("labels", []):
        if label["name"] == LABEL_NAME:
            return label["id"]
    return service.users().labels().create(userId="me", body={"name": LABEL_NAME}).execute()["id"]


# ------------------------------------------------------------ commands
def cmd_check(_args) -> None:
    status = {
        "python": sys.version.split()[0],
        "packages_missing": missing_packages(),
        "credentials_file": str(CREDS_PATH),
        "credentials_found": CREDS_PATH.exists(),
        "signed_in": TOKEN_PATH.exists(),
    }
    steps = []
    if status["packages_missing"]:
        steps.append(f"Install packages: {PIP_CMD}")
    if not status["credentials_found"]:
        steps.append("Create credentials.json: follow references/gmail-setup.md")
    if not status["signed_in"]:
        steps.append("Sign in: python scripts/gmail_tool.py auth")
    status["ready"] = not steps
    status["next_steps"] = steps
    print(json.dumps(status, indent=2))


def cmd_auth(args) -> None:
    if args.reset and TOKEN_PATH.exists():
        TOKEN_PATH.unlink()
    service = get_service(interactive=True)
    profile = service.users().getProfile(userId="me").execute()
    print(json.dumps({"signed_in_as": profile.get("emailAddress"), "ok": True}))


def cmd_fetch(args) -> None:
    service = get_service(interactive=True)
    n = max(1, min(args.max, 50))
    query = f"is:unread -label:{LABEL_NAME} newer_than:{max(1, args.days)}d"
    refs = service.users().messages().list(userId="me", q=query, maxResults=n).execute().get("messages", [])
    emails = []
    for ref in refs:
        msg = service.users().messages().get(userId="me", id=ref["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        emails.append({
            "id": msg["id"],
            "thread_id": msg.get("threadId", ""),
            "from": headers.get("from", ""),
            "subject": headers.get("subject", "(no subject)"),
            "date": headers.get("date", ""),
            "body": extract_body(msg["payload"]) or msg.get("snippet", ""),
        })
    print(json.dumps(emails, indent=2, ensure_ascii=False))


def cmd_draft(args) -> None:
    body = sys.stdin.read().strip()
    if not body:
        fail("No reply text received on standard input.")
    service = get_service(interactive=True)
    orig = service.users().messages().get(
        userId="me", id=args.id, format="metadata",
        metadataHeaders=["From", "Reply-To", "Subject", "Message-ID"],
    ).execute()
    headers = {h["name"].lower(): h["value"] for h in orig["payload"].get("headers", [])}
    to = headers.get("reply-to") or headers.get("from", "")
    if not parseaddr(to)[1]:
        fail("Could not find the sender's address on the original message.")
    msg = build_reply(to, headers.get("subject", ""), body, headers.get("message-id", ""))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    draft = service.users().drafts().create(
        userId="me", body={"message": {"raw": raw, "threadId": orig.get("threadId")}}
    ).execute()
    print(json.dumps({"draft_id": draft["id"], "to": to, "sent": False}))


def cmd_label(args) -> None:
    service = get_service(interactive=True)
    label_id = ensure_label(service)
    service.users().messages().batchModify(userId="me", body={"ids": args.id, "addLabelIds": [label_id]}).execute()
    print(json.dumps({"labeled": len(args.id), "label": LABEL_NAME}))


def cmd_log_lead(args) -> None:
    path = Path(args.csv)
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "name", "company", "need", "from", "subject", "priority"])
        w.writerow([datetime.now().isoformat(timespec="minutes"), args.name, args.company,
                    args.need, args.sender, args.subject, args.priority])
    print(json.dumps({"logged": args.name, "csv": str(path.resolve())}))


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Gmail helper for the inbox-triage skill (never sends email)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(func=cmd_check)
    a = sub.add_parser("auth"); a.add_argument("--reset", action="store_true"); a.set_defaults(func=cmd_auth)
    f = sub.add_parser("fetch"); f.add_argument("--max", type=int, default=15); f.add_argument("--days", type=int, default=7)
    f.set_defaults(func=cmd_fetch)
    d = sub.add_parser("draft"); d.add_argument("--id", required=True); d.set_defaults(func=cmd_draft)
    lb = sub.add_parser("label"); lb.add_argument("--id", nargs="+", required=True); lb.set_defaults(func=cmd_label)
    lg = sub.add_parser("log-lead")
    lg.add_argument("--name", required=True); lg.add_argument("--company", default=""); lg.add_argument("--need", default="")
    lg.add_argument("--from", dest="sender", default=""); lg.add_argument("--subject", default="")
    lg.add_argument("--priority", default="high", choices=["high", "medium", "low"])
    lg.add_argument("--csv", default="inbox-triage-leads.csv")
    lg.set_defaults(func=cmd_log_lead)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
