---
name: not-found-and-secrets
description: >-
  How to record unknown facts as Not Found and keep secrets, tokens, and patron
  data out of output. Use when writing any artifact, code, test, log, or chat
  text that touches missing data, Jira or Confluence credentials, .env values,
  or patron phone numbers.
---

# Not Found and secrets

## Unknown facts

- When a required fact is missing, write `Not Found`. Do not use a placeholder or a guess.
- A missing patron phone or a missing `readySince` is `Not Found`, not an empty string and not a made-up value.
- Validate user-supplied input such as the pickup window. Reject a bad value with a clear error that names the value. Do not guess what the user meant.

## Secrets

- Do not read, print, or commit `.env`, `config/jira.local.json`, key files, or credential files. `.env.example` and `config/jira.example.json` may be read.
- Load the story only through `python scripts/load_user_story.py`. It reads the Jira or Confluence token without printing it.
- Do not echo environment variables or tokens into chat, logs, artifacts, or the page.
- Keep patron phone numbers out of logs.

```text
# Bad
"jira": { "apiToken": "ATATT3x..." } committed in config/jira.example.json
phone: ""   (when the hold has no phone)

# Good
Put the token only in config/jira.local.json, which is gitignored, and run the loader script.
phone: Not Found
```
