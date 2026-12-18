---
name: return-rail
description: Hand work from one Claude session to another and get the result back without a watcher or poller. Use when delegating a run (tests, a migration dry-run, a deploy check) to another session or background agent, when writing a brief for one, or when you are the session doing such a run and must report back.
---

# Return rail

Read `reference.md` in this skill's folder for the full convention. In short:

## When you hand work off (requester)

End the brief with two lines:

```
Fails if: <what counts as wrong, or what must not change>
RETURN TO: <your session name exactly as the agent list prints it>
```

Then stop. Don't poll, sleep, or watch a log. Your next turn starts from the reply.

## When you run handed-off work (runner)

- If you can't start at once, reply once right away: `queued behind <what>`.
- Your last step is one message to the `RETURN TO` name (the user's own session that asked for the run): pass and fail counts, the names of failing tests, the commit hash. 300 words or fewer, with no secrets or personal data.
- If the send fails, write the same text to a local file, `reports/returns/<requester>_<date>.md`, in the requester's project folder and say so in your final message.

## Why

Pollers burn tokens, outlive their purpose, and need a hard stop. A one-shot message costs little, leaves a record, and fails visibly. The word cap keeps the requester's context small, and the no-secrets rule makes the message safe to land anywhere.
