---
name: agent-guardrails
description: Safety habits for an agent working with secrets, CI systems, browsers and generated files. Use when handling API keys or passwords, reading CI or GitHub Actions results, driving a browser, publishing something built from logs or transcripts, or when the user asks how to keep an agent from leaking credentials.
---

# Agent guardrails

## Secrets

- Never echo, print, commit, upload or paste a secret value, even partly. Refer to secrets by store and name only.
- Never ask the user to paste a key into the chat. Have it entered somewhere the agent never sees: a hidden-input dialog that pipes the value into the system keychain, or the provider's own settings page. The value must never go through command arguments, environment dumps, terminal history or the transcript.
- Don't write credential values into config files. Write a small setup step the user runs, which reads the value from their secret store.
- Batch credential rotation into one final security pass. Don't propose it mid-task.

## CI and GitHub

- Read run summaries and check results, not raw job logs. Raw logs can echo tokens and environment values.
- Don't run commands that print an auth token or fetch full Actions logs unless the user asks for that specific thing.
- Pair this habit with a least-scope token. A habit is a tripwire, not a sandbox.

## Browsers

- Prefer a separate, agent-owned browser profile. Use the user's own logged-in browser only when the task needs their sessions.
- Reuse one tab and navigate it. Open a new tab only when none can be reused, and open it in the background.
- Close every tab you opened, on every exit path, before ending the turn.
- Before any click or keystroke on a screen, take a fresh screenshot and confirm the right app is in front. Prefer page-structure tools to pixel clicks.

## Generated files fail closed

Anything built from transcripts, logs or tool output is assumed to contain personal data or secrets until a scan proves otherwise. Scan before you publish, share or commit it, and report what the scan covered.

## Background

The full repository (https://github.com/park11innyc-lgtm/agent-ops-kit) has hooks that enforce the CI-log and browser-tab rules automatically, for installing yourself.
