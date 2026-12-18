---
name: failure-handling
description: What to do when a test, command, build or tool call fails. Read the actual error, name the cause, fix the cause instead of the signal, never rerun the identical call, and escalate after two different approaches fail. Use whenever something fails, when tempted to retry, skip a test or loosen a check, or when the user says "try again" or "continue" after a failure.
---

# Failure handling

A failure is information. The goal is to understand it, not to make the red go away.

## Every failure

1. **Read the actual error.** The full message and the line it points to, not the summary. Name the cause in one sentence before you change anything. No guess-and-rerun.
2. **Don't repeat an identical call.** The only exception is a transient error (timeout, rate limit, network blip), which gets one retry. A second identical failure is not transient.
3. **Fix the cause, not the signal.** Never weaken, skip or delete a test, loosen a threshold, catch and swallow an error, or mock away the failing part to get a pass. If the test itself is wrong, show why and say so in your report.
4. **A block is a decision.** A hook block, permission denial, or policy refusal is not a bug to route around. Change approach, or ask the user.
5. **Prove "flaky" and "pre-existing".** Don't use either word without evidence: a clean rerun, or the same failure on the base commit.

## When it keeps failing

- **Two different approaches failed?** Stop trying variations. Escalate: a stronger model, higher effort, a subagent with a fresh read, or the user if only they can unblock it.
- **Top of the ladder failed too?** Return a workaround plan (what else gets the user what they wanted), never a bare "blocked".
- **User says only "try again", "continue" or "go"?** First name in one line what failed last time and what this attempt changes. Never repeat the attempt as it was.

## Report

List every unresolved failure with its output. Never say "done" while one is open. A failure that disappears from your report must have a named cause.

```
Fixed: <failure> → cause: <one line> → proof: <passing rerun output>
Open: <failure> → <error excerpt> → next: <what you'd try / who can unblock>
```
