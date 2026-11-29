# 📬 Inbox Agent

An AI email assistant that reads your unread Gmail, **classifies** each message (lead, support, billing, spam…), **drafts replies**, and **logs sales leads** to a spreadsheet.
A human stays in control: the agent only saves drafts and **never sends** anything.

Built by **Kristian Carlo Q. Rosales** · [GitHub](https://github.com/KristianRosales-coder)

## What it does

```
Gmail (unread) ─► Claude (classify + summarize + draft) ─► Gmail drafts   (you approve)
                                                        ├► output/leads.csv
                                                        └► "AI-Triaged" label (no double work)
```

- **Structured outputs:** Claude must answer in a strict JSON schema, so the results are always machine-readable.
- **Prompt-injection safe:** email text is treated as untrusted data. The sample spam email tries to "ignore previous instructions" and fails.
- **Human-in-the-loop:** replies are saved as drafts only.
- **Demo mode:** runs on sample emails with keyword rules. No API key, no cost.

## Quick start (free, 1 minute)

```powershell
cd projects/inbox-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py --demo
```

## Use Claude (paid API, a few cents per run)

1. Create an API key at https://platform.claude.com and add credits.
2. Copy `.env.example` to `.env` and paste your key.
3. Run on the sample emails: `python main.py --demo --claude`

## Connect Gmail (free)

1. Go to https://console.cloud.google.com and create a project.
2. Enable the **Gmail API**.
3. Under **OAuth consent screen**, choose *External* and add your own Gmail as a **test user**.
4. Under **Credentials**, create an **OAuth client ID** of type **Desktop app**. Download it as `credentials.json` and put it in this folder.
5. Run `python main.py`. A browser opens once so you can allow access, and a `token.json` is saved.

`credentials.json`, `token.json` and `.env` are in `.gitignore`. Never upload them.

## Files

| File | Purpose |
|---|---|
| `main.py` | Command-line entry point and the triage loop |
| `agent.py` | Prompt, JSON schema, Claude call, demo rules |
| `gmail_client.py` | Read mail, save drafts, add labels |
| `sample_emails.json` | Six realistic test emails |

## Ideas for v2
- Write leads to Google Sheets instead of CSV
- Run it automatically every 15 minutes (Task Scheduler / cron)
- Send a Telegram summary after each run
- A small web dashboard to approve drafts
