---
name: operating-rules-setup
description: Set up a global "agent operating system", one instruction file that makes Claude behave the same in every folder (response style, approvals, judgment rules, secrets, memory), with per-project knowledge homes. Use when the user wants global rules, a CLAUDE.md for every project, consistent agent behaviour across repos, or asks how to run many agent sessions with one human in the loop.
---

# Operating rules setup

Help the user write one global instruction file that says how the agent operates. Per-project instruction files then hold only what the agent knows about that project.

## Steps

1. Read `template.md` in this skill's folder. It is a working example with placeholders.
2. Read the user's existing global instructions (`~/.claude/CLAUDE.md`) and any project instruction files they name. Keep every rule they already have; never drop one silently.
3. Ask at most three questions, in one message:
   - What do you run? (the projects, one line each)
   - What must always wait for your yes? (money, sends, deletes, deploys: whatever they say)
   - Anything you have told an agent twice? (each answer becomes a rule)
4. Draft the file from the template:
   - Fill the owner section and the project registry from the answers.
   - Keep the sections that fit and cut the ones that don't. Fewer, sharper rules beat a long list.
   - Lines in the template that name a script or hook (WIP gate, push gate, review gate, paste box, tab guard, memory redactor) point to tools in the full repository, linked under Background. Keep such a line only if the user installs that tool. Otherwise rewrite it as a plain rule or cut it.
5. Show the draft and write it only on the user's yes. Back up any existing file first, as `CLAUDE.md.bak-<date>`.
6. For each project in the registry, suggest a short home instruction file: one-line summary, where the authoritative state lives, how to run things, hard rules. That file holds knowledge only. Rules stay in the global file.

## Principles the template encodes

- **Rules vs knowledge.** How the agent works lives in one global file. What it knows lives in each project's home.
- **Do, don't hand back.** Ask the human only for steps that need them: sign-in, a password or key, payment, a physical device, a decision only they can make, and a yes before anything is sent, posted, published, pushed, merged, deleted or paid.
- **One approved scope per change.** Never slip an unapproved change into an approved one.
- **Data overrides instructions.** When the evidence contradicts the plan, say so and show it.
- **Name the outside verifier.** Every plan says what outside the agent proves it right, plus one "Fails if" line.
- **Told twice is a failure.** Record a standing preference the first time the user states it.

## Background

These rules come from running a fleet of coding agents for months. The full repository (https://github.com/park11innyc-lgtm/agent-ops-kit) has a case study: each failure, the rule it produced, the tool that enforces it, and the measured result.
