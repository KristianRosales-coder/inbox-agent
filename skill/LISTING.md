# Agensi listing (copy into the upload form)

**Name:** Inbox Triage

**Price:** Free (v1)

**Agensi tools to select:** none. The skill uses the Gmail API with the buyer's own Google account, and the host agent (Claude Code, Codex, Cursor) does the classifying and writing, so no extra API keys are needed.

**Short description (one line):**
Turn your unread Gmail into a prioritized summary, with reply drafts ready to approve and sales leads logged to a CSV. It never sends anything.

**Full description:**
Inbox Triage lets your AI agent catch you up on email in one command.

- Reads your unread Gmail from the last 7 days
- Sorts every email: lead, support, billing, personal, newsletter or spam
- Puts high-priority emails first, with a one-line summary of each
- Writes reply drafts for the ones that need an answer, and saves only the ones you approve as Gmail drafts
- Logs sales leads (name, company, need) to a CSV
- Labels processed mail `AI-Triaged`, so nothing is handled twice

**Safe by design**
- Never sends, deletes or archives email: drafts only
- Treats email text as untrusted, so phishing emails that try to give your agent instructions are flagged as spam
- Runs locally with your own Google credentials; your mail goes only between your computer and Google

**Requirements**
- Python 3.9+ and `pip install google-api-python-client google-auth-oauthlib`
- A free Google Cloud OAuth "Desktop app" client for your own Gmail (about 5 minutes; the step-by-step guide is included in `references/gmail-setup.md`, and the agent walks you through it)

**Try saying:** "Triage my inbox", "Catch me up on email", "Draft replies to my unread emails", "Find sales leads in my inbox"

**Source:** https://github.com/KristianRosales-coder/inbox-agent
