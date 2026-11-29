"""Small wrapper around the Gmail API: read unread mail, save drafts, label processed mail.

The agent NEVER sends email. It only saves drafts, so a human approves every reply.
"""
from __future__ import annotations

import base64
from email.mime.text import MIMEText
from pathlib import Path

from agent import Email

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",   # read mail + add labels
    "https://www.googleapis.com/auth/gmail.compose",  # create drafts
]
LABEL_NAME = "AI-Triaged"
HERE = Path(__file__).parent


def get_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    token_path, creds_path = HERE / "token.json", HERE / "credentials.json"
    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES) if token_path.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not creds_path.exists():
                raise SystemExit("credentials.json not found. See README.md > 'Connect Gmail'.")
            creds = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES).run_local_server(port=0)
        token_path.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def _ensure_label(service) -> str:
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for label in labels:
        if label["name"] == LABEL_NAME:
            return label["id"]
    return service.users().labels().create(userId="me", body={"name": LABEL_NAME}).execute()["id"]


def _body_text(payload) -> str:
    """Find the plain-text part of a (possibly multipart) message."""
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []) or []:
        text = _body_text(part)
        if text:
            return text
    return ""


def fetch_unread(service, max_results: int = 10) -> list[Email]:
    query = f"is:unread -label:{LABEL_NAME} newer_than:7d"
    resp = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    emails = []
    for ref in resp.get("messages", []):
        msg = service.users().messages().get(userId="me", id=ref["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        emails.append(Email(
            id=msg["id"], thread_id=msg.get("threadId", ""),
            sender=headers.get("from", ""), subject=headers.get("subject", "(no subject)"),
            body=_body_text(msg["payload"]) or msg.get("snippet", ""),
        ))
    return emails


def save_draft(service, email: Email, reply_text: str) -> str:
    msg = MIMEText(reply_text)
    msg["to"] = email.sender
    msg["subject"] = email.subject if email.subject.lower().startswith("re:") else f"Re: {email.subject}"
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    body = {"message": {"raw": raw, "threadId": email.thread_id}}
    return service.users().drafts().create(userId="me", body=body).execute()["id"]


def mark_triaged(service, email: Email) -> None:
    label_id = _ensure_label(service)
    service.users().messages().modify(userId="me", id=email.id, body={"addLabelIds": [label_id]}).execute()
