# Results: intentional operation vs "just prompting"

The metrics were fixed in [`PREREG.md`](PREREG.md) and committed before the new figures below were computed. The
cited report figures were already known when it was written, and the prereg says so. Raw rows come from a frozen
snapshot taken on 2026-12-17 (ledger and gate log, SHA-256 recorded privately). One script produced every figure,
and only counts and rates are published. There is no randomized control, so each row says which kind of comparison
it is.

## Review gate (a second model family reviews every production unit)

Counterfactual: these findings were raised on agent-built code by a reviewer that is not the building agent. A
prompt-and-ship loop has no such reviewer. The ledger does not link each finding to a "done" claim, so I do not
claim that every one would have shipped.

| ID | Metric | Value |
|---|---|---:|
| R1 | Units under review | 472 |
| R1 | Findings raised | 8,640 |
| R1 | of which critical or high | 2,881 (20 critical, 2,861 high) |
| R1 | Fixed / dismissed with a written reason / open | 4,605 / 996 / 3,039 |
| R1 | Critical+high: fixed / dismissed / open | 2,201 / 441 / 239 |
| R2 | Share acted on, all findings: fixed ÷ (fixed + dismissed) | 82.2% |
| R2 | Share acted on, critical+high | 83.3% |
| R3 | Units whose review found nothing (null) | 146 of 472 (31%) |
| — | Units with at least two recorded reviews (older histories are incomplete, so this is a floor) | 243; median 4 |

Caveats. R2 is a share of findings acted on, not precision. "Fixed" does not prove a finding was real, and a
dismissal is not always a false alarm: 96 of the 996 dismissals are marked as duplicates of another finding. Of the
3,039 open findings, 2,800 are medium or low, which wait for one weekly batch by rule. The 239 open critical or
high findings break the rule that those are fixed when they appear.

## Ship gate (no merge without a review at the head commit)

Window: the gate's first logged decision (2026-11-02) to 2026-12-17.

| ID | Metric | Value |
|---|---|---:|
| S1 | Gate decisions: pass / blocked / override | 142 / 227 / 18 |
| S2 | Identifiable pull requests / blocked at least once | 158 / 97 |
| S2 | Blocked, then passed after their last block with no override | 59 |
| S2 | Blocked, later cleared by a logged override | 10 |
| S2 | Blocked, not passed after their last block (closed, parked, still open) | 28 |
| S3 | Override share of pass-or-override decisions (null check) | 11.3% (18 of 160), each with a logged reason |
| — | Rows with no identifiable PR: 57 blocked (the gate could not parse the PR and failed closed), 3 overrides | 60 |
| — | Rows where a failing hosted CI check was replaced by a mirror CI run (not decisions, reported apart) | 525 |

Why blocked rows were blocked (a row can carry several reasons): the merge command was not bound to the checked
commit 78; the PR could not be read, so the gate failed closed 67; no review at the head commit 64; approval missing or older
than the head commit 50; required security audit missing 49; checks failing or unfinished 44; an open
critical/high finding 30; other 31. The 78 binding blocks show the gate demanding the binding. They are not 78
observed cases of a different commit about to ship.

## Before/after and window comparisons (cited from internal reports, not recomputed here)

| ID | Metric | Earlier or wider window | Later window | Source |
|---|---|---:|---:|---|
| P1 | Code-changing chats that started from a plan | 3% (18 of 650, outside session profile, 12-07) | 42% (19 of 45, first 6 days under the plan-first rule) | Monthly correction-mining report, 12-14 |
| V1 | "Reported done; the live surface wasn't" corrections per 30 days | 5.5 (baseline to 10-12) | 0 (30 days to 12-14) | same |
| — | Chat finals with a `Verified:`/`Unverified:` line | 13% (30-day window) | 40% (6 days since the rule, inside that window) | same |
| — | Chat finals within the 5-line cap (**no gain, possibly worse**) | 76% (30-day window) | 69% (6 days since the rule, inside that window) | same |
| — | Unattended runs printing the required CLOSEOUT line (**not yet working**) | — | 18% (40 of 226) | same |
| — | Session effort level (**not working**: per-task effort is not reaching sessions) | — | All 1,122 sessions ran at medium | same |

P1's later window covers six days and 45 chats: a direction, not an effect size. The "finals" rows count the last
assistant message before each user turn, so they include questions and interim notes, not only finished work.

## Nulls

| ID | Metric | Result |
|---|---|---|
| N1 | Reruns avoided by the vague-retry rule | Not measurable: no log separates an avoided rerun from one never attempted. Bare retry prompts ran about 5 a day after the rule, with no comparable baseline. |
| D1 | Verdicts changed by a forced-dissent rerun | Not measurable: weekly rules audits carry a dissent field per proposed change, but none records whether it changed the verdict, and some are left as TODO. |
| — | Model and effort routing outcome | No A/B exists, and per-task effort is not yet reaching sessions (above). The routing table rests on cost measurements, not measured output quality. |

## Deviations
- The block-reason breakdown was not pre-registered. It was added to explain S1 and is descriptive only.
- S3 was pre-registered as a share of "merges". One PR can log several pass rows, so it is reported as a share of
  pass-or-override decisions.
- S2 was tightened after the independent review: chronological order (a pass must come after the PR's last block),
  and rows with no identifiable PR are excluded and counted apart.
- The re-review count was not pre-registered. It was corrected after review from "≥1 history entry" (343, which
  counted the current review) to "≥2 entries" (243).
- Figures moved from a first read (8,612 findings) to the frozen snapshot (8,640) because the live ledger kept
  growing; the snapshot figures are the ones published.
