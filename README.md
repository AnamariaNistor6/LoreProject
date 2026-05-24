# Lore — The Story Behind Your Code

> *An AI-powered developer workflow assistant that captures intent in real time and synthesizes it into a human-readable narrative for code reviewers.*

---

## The Problem

When a pull request lands for review, the historical development context is already gone.  
Why was this function rewritten? Why did the database config change at 2 AM?  
Reviewers are left guessing. Lore fixes this **upstream**.

## How It Works

```
┌─────────────────────────────────────────────────────────┐
│  Developer's Machine  (trusted zone)                     │
│                                                         │
│  lore start                                             │
│      │                                                  │
│      ▼                                                  │
│  File Watcher  ──► Diff Engine  ──► Significance Check  │
│                                          │              │
│                               trivial ◄──┤              │
│                                          │ significant  │
│                                          ▼              │
│                                    Lore Guard           │
│                                  (secret scanner)       │
│                                          │              │
│                         block ◄──────────┤              │
│                                          │ clean/redact │
│                           ──────────────── boundary ─── │
│                          ↓ only safe diffs cross here   │
└──────────────────────────┼──────────────────────────────┘
                           ▼
                     AI API (Gemini / OpenAI)
                           │
                           ▼
                       LORE.md  ──► attach to PR
```

1. **`lore start [path]`** — Lore begins watching the project silently
2. **File saved** → diff computed, classified as trivial or significant
3. **Significant change** → Lore Guard scans for secrets; prompts developer *at idle time* (not mid-keystroke)
4. **Developer answers** in one sentence (or skips)
5. **`lore finish`** → all diffs + explanations sent to AI once; narrative generated; saved as `LORE.md`

---

## Lore Guard (Security Feature)

Before any diff leaves the machine, Lore scans for:

| Secret Type | Example |
|---|---|
| AWS Access Keys | `AKIA...` |
| Passwords | `password = "hunter2"` |
| Database URLs | `postgres://user:pass@host` |
| API Keys | `api_key = "sk_live_..."` |
| JWT Tokens | `eyJ...` |
| Private Keys | `-----BEGIN RSA PRIVATE KEY-----` |
| GitHub / Stripe tokens | `ghp_...`, `sk_live_...` |

If a secret is found, the developer chooses:
- **Block** — diff is not captured at all
- **Redact** — secret value replaced with `[REDACTED]` before sending *(default)*
- **Override** — send as-is (developer's explicit choice)

---


### Options

```
python main.py start [path] [--idle MINUTES] [--relaxed]

  path          Directory to watch (default: current directory)
  --idle N      Minutes of inactivity before prompting (default: 2)
  --relaxed     Only prompt every 30 minutes
```

---

## Example Output (LORE.md)

```markdown
## Summary
Sarah refactored the authentication module to replace the deprecated JWT library
and hardened the database configuration to use environment variables.

## Development Story
The session began with a significant change to `auth/login.py` — Sarah removed
the old `python-jwt` dependency after it started throwing intermittent timeout
errors on token refresh under load. She replaced it with `PyJWT`, updating
the token generation and validation logic accordingly.

Next, she updated `config/database.py`. Lore Guard flagged a hardcoded
database password in this diff, which Sarah chose to redact — the connection
string was updated to pull credentials from environment variables instead,
a good security improvement. She noted: *"prod DB creds were accidentally left in from local testing."*

Finally, she added input validation to the `/login` endpoint in `api/routes.py`,
preventing empty username submissions that were causing 500 errors in staging.

## Key Decisions
- Switched JWT library to resolve timeout errors under load
- Moved DB credentials to environment variables (triggered by Lore Guard)
- Added validation to `/login` endpoint before further feature work
```

---
