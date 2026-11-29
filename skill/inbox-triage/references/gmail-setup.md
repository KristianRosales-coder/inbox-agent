# Gmail setup (one time, free, about 5 minutes)

The skill reads your mail through Google's official Gmail API. You create your own private "app" in Google Cloud, so your mail goes only between your computer and Google. Nobody else gets access.

1. Open https://console.cloud.google.com and sign in with the Gmail account you want to triage. Create a new project (any name, for example "Inbox Triage").
2. Go to **APIs & Services → Library**, search for **Gmail API**, and click **Enable**.
3. Go to **APIs & Services → OAuth consent screen** (it may be called **Google Auth Platform**). Choose **External**, enter an app name and your email, and save.
4. On the **Audience** (or **Test users**) page, click **Add users** and add your own Gmail address. Skipping this causes "Access blocked".
5. Go to **Credentials** (or **Clients**) → **Create client** → **OAuth client ID** → Application type **Desktop app** → **Create**.
6. Click **Download JSON**. Rename the file to `credentials.json` and move it to:
   - Windows: `C:\Users\<you>\.inbox-triage\credentials.json`
   - macOS / Linux: `~/.inbox-triage/credentials.json`
   (Create the `.inbox-triage` folder if it doesn't exist.)
7. Run `python scripts/gmail_tool.py auth`. A browser opens. Choose your account and allow access. You may see "Google hasn't verified this app": that's expected for a personal app, so click **Continue**.

A `token.json` is saved next to `credentials.json`, so you won't need to sign in again.

## What access is requested
| Permission | Why |
|---|---|
| `gmail.modify` | Read unread mail and add the `AI-Triaged` label |
| `gmail.compose` | Create reply drafts |

The skill never sends, deletes or archives email.

## Removing access
Delete the `.inbox-triage` folder, and revoke the app at https://myaccount.google.com/permissions.
