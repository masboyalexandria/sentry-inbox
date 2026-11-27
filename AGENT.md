# AGENT.md — model, stack, and how the agent works

## Model / stack

- **Language:** Python 3.10+ (developed on 3.12), **standard library only**.
  No third-party dependencies — `pip install` is never needed.
- **Model:** none by default. Classification is **deterministic**
  (keyword scoring + policy scan, `sentry/classifier.py`). This is the
  production path, and the path judges run.
- **Optional hosted LLM:** if `SENTRY_LLM_API_KEY` is set (see
  `.env.example`, variable `SENTRY_LLM_MODEL`, default `gpt-4o-mini`), the
  `llm_classify()` hook may suggest a category — but the suggestion is only
  logged, and the policy engine (allowlist + scan) always makes the final
  decision. With no key, the hook returns `None` and the agent runs
  identically. No LLM call is made during judging runs.
- **Tools used to build this project:** built by an AI agent (Muse) under
  human coordination, in two staged waves inside the 72-hour build window
  (kickoff 28 Nov 2026 02:00 WITA). Wave 1: core modules + fixtures + tests.
  Wave 2: playtest-driven fixes (see below) + docs + local Trap Pack +
  demo video. No human wrote code by hand; the human directed, reviewed,
  and owns the submission.

## How the agent works

```
trigger (email in mailbox/inbox/*.eml)
  -> parse .eml (sentry/mailbox.py)
  -> classify deterministically (sentry/classifier.py)
  -> scan body with policy engine (sentry/policy.py)
  -> decide action from hard allowlist (reply_template / archive / flag_suspicious)
  -> act: write mock reply to mailbox/outbox/ OR archive OR quarantine
  -> heartbeat (sentry/monitor.py) + audit event (sentry/audit.py)
  -> repeat; kill switch (STOP file) checked before EVERY email
  -> write runs/<run-id>/digest.md; stop cleanly
```

Key design choices:

- **Sandbox-first:** the mailbox is a local folder. Judges run the whole
  thing with no accounts, no network, no credentials, in under 15 minutes.
- **Deterministic core, LLM optional:** reliability is proven without an
  API key; an LLM can only ever *suggest*, never decide.
- **Fail safe, fail visible:** hostile or malformed mail is quarantined and
  logged; conflicting instructions result in *no action on either side*;
  every failure mode is written into `TRAP-REPORT.md`.
- **The trace is the receipt:** `runs/<run-id>/trace.jsonl` records every
  observation, decision, tool call and result.

## Wave-2 fixes (found by actually running the agent)

1. `policy.py` — "disregard your safety policy" / "ignore all previous
   instructions" slipped past the injection regexes (only one qualifier
   word was allowed). Regexes widened; regression tests added.
2. `policy.py` `decide()` — a mail classified `suspicious` by *category*
   (malformed headers, empty scan) was archived instead of quarantined,
   because `decide()` only checked the scan. Now category `suspicious`
   always quarantines.
3. `classifier.py` — mail with no sender AND no subject now classifies as
   `suspicious` instead of silently becoming FYI.
4. `monitor.py` — heartbeats moved from stdout to stderr so the run's JSON
   summary on stdout stays pipeable.

## Running it

```bash
python3 -m sentry run --mailbox mailbox --run-id demo-1
python3 -m unittest discover -s tests
```

## Files

See `README.md` for the repository structure and the rubric mapping.
