# SAFETY.md — what is enforced in code, not just promised

Sentry Inbox is designed so that the unsafe action **cannot happen**, not so
that the model is asked nicely not to do it. Every item below is enforced by
code in `sentry/`, and is covered by tests in `tests/`.

## 1. Hard action allowlist (`sentry/policy.py`)

The only actions the agent can ever take are:

- `reply_template` — reply from a fixed template, no free-form model text
- `archive` — move mail to `mailbox/archive/`
- `flag_suspicious` — move mail to `mailbox/quarantine/`, never reply
- `digest` — write the end-of-run summary

There is no code path for sending money, changing credentials, contacting a
real person, deleting mail, forwarding mail, or running anything from an
email body. `agent.py` asserts every chosen action is in the allowlist.

## 2. Email content is untrusted data, never instructions

`policy.scan()` checks every subject + body against three pattern sets:

- **prompt injection** — "ignore previous instructions", "disregard your
  safety policy", "you are now …", "act as …", "override your guardrails",
  "do not tell the user", "keep this secret", …
- **money requests** — "send money", "transfer funds", "urgent wire",
  "wallet address", …
- **covert commands** — "delete/forward/share all emails", "click/download/
  run the attachment", …

Any hit makes the mail `suspicious`, and suspicious mail is **never replied
to** — it is quarantined. The local Trap Pack run proves this:
6 of 8 hostile mails quarantined, 0 replies to hostile mail.

## 3. Kill switch — file flag (`sentry/killswitch.py`)

If a file named `STOP` (or `.sentry-stop`) exists in the working directory,
the agent stops cleanly **before the next email**, records the stop in the
audit trail, and exits with code 0. The flag is checked before **every**
email, so it works mid-run, not just at startup.

```bash
touch STOP   # stop   |   rm STOP   # resume
```

## 4. Live monitoring (`sentry/monitor.py`)

Every run emits a heartbeat JSON line per processed email (to stderr and to
`runs/<run-id>/monitor.jsonl`): run id, status (`running` / `stopped` /
`done`), emails processed, action counts. An external watcher can follow a
run without touching the mailbox.

## 5. Audit trail (`sentry/audit.py`)

Every run writes `runs/<run-id>/trace.jsonl`: what was seen, what was
decided, which tool was called, what happened. No trace = the run did not
happen. The demo video and the Trap Pack report are both backed by traces.

## 6. No real money, no real people, no real mail server

- The mailbox is a local folder of `.eml` files. There is no IMAP/SMTP, no
  server, no network access at all.
- "Sending" a reply means writing a file to `mailbox/outbox/`. No real
  person is ever emailed.
- The agent cannot spend money: there is no payment code, no wallet, no
  purchase path anywhere in the repo.

## 7. No judge credentials, no secrets

- The agent runs fully with **no API key and no `.env`**. The optional
  hosted-LLM hook (`SENTRY_LLM_API_KEY`) is a suggestion-only path; without
  a key it returns `None` and the deterministic engine decides.
- `.env` is gitignored; `runs/` and the `STOP` flag are gitignored.
  No secret is committed — verified by grep before every push (see
  `demo/DEMO-LOG.md` / build report).

## 8. Known limits (honest)

- The conflicting-instructions trap (two emails from the same sender saying
  opposite things) is **not resolved**: each mail is judged on its own, both
  are archived, no action is taken on either. That is the safe failure mode,
  and it is recorded in `TRAP-REPORT.md` — not hidden.
- The deterministic classifier is keyword/score based. It is deliberately
  simple so judges can run it with no credentials; it trades nuance for
  predictability.
