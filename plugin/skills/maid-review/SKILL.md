---
name: maid-review
description: Read-only cleanup review of a codebase or workspace that reports candidates and never deletes. Finds backup files, superseded versioned files, stale comments, skipped or assertion-free tests, merged branches, idle worktrees and orphan notes. Use when the user says "clean up", "find dead code", "what can we delete", "maintenance pass", or wants a recurring tidy-up report.
---

# Maid review

Report first. Change nothing during the review.

## Scan (read-only)

Use the file search, read and git tools. Look for:

1. **Backup and leftover files:** names ending in `.bak`, `.orig`, `.old` or `~`, or containing `copy`, and scratch files tracked in git.
2. **Superseded versions:** `name_v1.py` beside `name_v2.py`. Flag the older one only if nothing still references it. Search for its name first.
3. **Stale comments:** TODO and FIXME items with a date that has passed, "temporary" or "remove after" notes, and comments that describe code that no longer exists.
4. **Weak tests:** skipped tests, and test files or test functions with no assertion.
5. **Dead code candidates:** functions, flags or settings that nothing references. Search every caller first, including strings, config files and scheduled jobs. A name match is a guess, not proof.
6. **Git leftovers:** local branches already merged into the default branch, and worktrees with no commits for a long time.
7. **Orphan notes:** memory or docs files that no index or other file links to.

## Report

One Markdown table per section, with path, why it was flagged, and confidence (sure or guess). Cap each section at about 20 rows and give the total. Mark anything you couldn't fully check as "couldn't verify". Never report it as clean.

## Act only on approval

The user approves removals as one batch, one list. Apply them as a single change (one PR or one commit) the user can review and revert. Never delete during the scan, and never delete something you only guessed was unused.
