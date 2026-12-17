---
name: done-check
description: Before saying work is done, fixed, shipped, published or deployed, read back the surface the user actually looks at and report what was verified. Use at the end of any task that changed a live system, a deployed page, a sheet, a message, a release or a published artifact, or when the user asks "is it done?" or "did it work?".
---

# Done check

"Done" means the thing the user looks at is right, not that the code path ran or an API returned 200.

## Before you say done

1. **Name the surface.** What will the user open to check this: the sheet row, the deployed page, the sent message, the PR, the published file? That surface is the target. Your own code path is not.
2. **Read it back.** Fetch or open that surface and compare it to what was asked. For a publish, read the published bytes. A "Published" status can be true while the content is wrong.
3. **Check under real conditions.** One quiet pass can hide trouble that only shows under load or with real data. Where it matters, check twice or with realistic input.
4. **Separate "couldn't read" from "isn't there".** A filtered read (head, a LIMIT, a grep) proves nothing about what falls outside the filter. If you couldn't read it, say so. Never report an all-clear from a blind check.
5. **Report every open failure with its output.** Never say done while a failure is still open. Don't call a failure "flaky" or "pre-existing" without proof, such as a rerun or the same failure on the base commit.

## End your message with one line

```
Verified: <what was read back> → <result>
```

or, when you could not check:

```
Unverified: <why, and what the user should look at>
```

## Never

- Weaken, skip or delete a test, loosen a threshold, or swallow an error to get a pass. If the test itself is wrong, show why.
- Treat a hook block or a permission denial as a bug to route around. It is a decision. Change approach or ask.
