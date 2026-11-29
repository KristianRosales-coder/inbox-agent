"""Inbox Agent - triage email, draft replies, log leads.

Usage:
  python main.py --demo            # sample emails + keyword rules (free, no setup)
  python main.py --demo --claude   # sample emails + Claude (needs ANTHROPIC_API_KEY)
  python main.py                   # your real Gmail + Claude
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

from agent import Email, Triage, triage_demo, triage_with_claude

HERE = Path(__file__).parent
OUT = HERE / "output"
ICONS = {"lead": "💼", "support": "🛠", "billing": "🧾", "personal": "👤",
         "newsletter": "📰", "spam": "🚫", "other": "•"}


def load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv(HERE / ".env")
    except ImportError:
        pass


def log_lead(email: Email, t: Triage) -> None:
    path = OUT / "leads.csv"
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "name", "company", "need", "from", "subject", "priority"])
        w.writerow([datetime.now().isoformat(timespec="minutes"), t.lead_name, t.lead_company,
                    t.lead_need, email.sender, email.subject, t.priority])


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # emoji-safe output on Windows
    except Exception:
        pass
    p = argparse.ArgumentParser(description="AI Inbox Agent")
    p.add_argument("--demo", action="store_true", help="use sample_emails.json instead of Gmail")
    p.add_argument("--claude", action="store_true", help="in demo mode, use Claude instead of keyword rules")
    p.add_argument("--max", type=int, default=10, help="max emails to process")
    args = p.parse_args()

    load_env()
    OUT.mkdir(exist_ok=True)
    use_claude = args.claude or not args.demo

    service = None
    if args.demo:
        emails = [Email(**e) for e in json.loads((HERE / "sample_emails.json").read_text(encoding="utf-8"))]
        emails = emails[: args.max]
    else:
        from gmail_client import fetch_unread, get_service
        service = get_service()
        emails = fetch_unread(service, args.max)

    if not emails:
        print("Inbox zero. Nothing to triage.")
        return

    mode = "Claude" if use_claude else "demo rules (free)"
    print(f"\nTriaging {len(emails)} emails with {mode}...\n")
    results, counts = [], {}
    for email in emails:
        t = triage_with_claude(email) if use_claude else triage_demo(email)
        counts[t.category] = counts.get(t.category, 0) + 1
        print(f"{ICONS[t.category]} [{t.priority:<6}] {t.category:<10} {email.subject[:55]}")
        print(f"    {t.summary}")

        if t.category == "lead":
            log_lead(email, t)
        if t.needs_reply and t.draft_reply:
            if service:
                from gmail_client import save_draft
                save_draft(service, email, t.draft_reply)
                print("    ✎ draft saved in Gmail (not sent)")
            else:
                print("    ✎ draft ready (see output/report.json)")
        if service:
            from gmail_client import mark_triaged
            mark_triaged(service, email)
        results.append({"email": email.model_dump(), "triage": t.model_dump()})

    (OUT / "report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    drafts = sum(1 for r in results if r["triage"]["draft_reply"])
    print("\n" + "─" * 50)
    print("Summary: " + ", ".join(f"{n} {c}" for c, n in sorted(counts.items(), key=lambda x: -x[1])))
    print(f"Drafts written: {drafts} · Leads logged: {counts.get('lead', 0)} → output/leads.csv")
    print("Nothing was sent. Review drafts before sending.\n")


if __name__ == "__main__":
    main()
