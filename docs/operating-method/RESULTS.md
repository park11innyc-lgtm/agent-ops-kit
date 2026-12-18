# Results: intentional operation vs "just prompting"

Metrics were fixed in [`PREREG.md`](PREREG.md) and committed before any number below was computed. Raw rows were
read on 2026-12-17 by one script; only counts and rates are published. No randomized control exists, so each row
says which kind of comparison it is.

## Review gate (a second model family reviews every production unit)

Counterfactual: in a prompt-and-ship loop, the building agent's "done" is the last check. Every finding below was
raised after that point.

| ID | Metric | Value |
|---|---|---:|
| R1 | Units under review | 471 |
| R1 | Findings raised | 8,612 |
| R1 | of which critical or high | 2,866 (20 critical, 2,846 high) |
| R1 | Fixed / dismissed with a written reason / open | 4,599 / 992 / 3,021 |
| R1 | Critical+high: fixed / dismissed / open | 2,200 / 437 / 229 |
| R2 | Precision proxy, all findings: fixed ÷ (fixed + dismissed) | 82.3% |
| R2 | Precision proxy, critical+high | 83.4% |
| R3 | Units whose review found nothing (null) | 146 of 471 (31%) |
| — | Units reviewed more than once (re-review after a change) | 343 of 471; median 4 rounds |

Caveats. "Fixed" means the finding was acted on, not that it was proven real; a dismissal needs a written reason,
so the dismissed share (17.7% of resolved findings) is a floor on false alarms, not a measurement of them. Most of
the 3,021 open findings are medium (2,792), which wait for one weekly batch by rule.

## Ship gate (no merge without a review at the head commit)

Window: the gate's first logged decision (2026-11-02) to 2026-12-17.

| ID | Metric | Value |
|---|---|---:|
| S1 | Gate decisions: pass / blocked / override | 142 / 227 / 18 |
| S2 | Pull requests seen / blocked at least once | 159 / 97 |
| S2 | Blocked, then later passed with no override | 63 |
| S2 | Blocked and never cleared the gate (closed, parked or still open) | 24 |
| S3 | Override share of pass-or-override decisions (null check) | 11.3% (18 of 160), each with a logged reason |
| — | Rows recording a failing hosted CI check replaced by a mirror CI run (not decisions; reported apart) | 525 |

Why blocked rows were blocked (a row can carry several reasons): merge not bound to the checked commit 78; PR
could not be read, so the gate failed closed 67; no review at the head commit 64; approval older than the head
commit 50; required security audit missing 49; checks failing or unfinished 44; an open critical/high finding 30;
other 31.

## Before/after (cited from internal reports, not recomputed here)

| ID | Metric | Before | After | Source |
|---|---|---:|---:|---|
| P1 | Code-changing chats that started from a plan | 3% (18 of 650, outside session profile, 12-07) | 42% (19 of 45, first 6 days under the plan-first rule) | Monthly correction-mining report, 12-14 |
| V1 | "Reported done; the live surface wasn't" corrections per 30 days | 5.5 (baseline to 10-12) | 0 (30 days to 12-14) | same |
| — | Chat finals carrying a `Verified:`/`Unverified:` line | 13% (30-day) | 40% (since the 12-08 rule) | same |
| — | Chat finals within the 5-line cap (**moved the wrong way**) | 76% (30-day) | 69% (since 12-08) | same |
| — | Unattended runs printing the required CLOSEOUT line (**not yet working**) | — | 18% (40 of 226) | same |

P1's "after" covers six days and 45 chats: a direction, not an effect size.

## Nulls

| ID | Metric | Result |
|---|---|---|
| N1 | Reruns avoided by the vague-retry rule | Not measurable: no log separates an avoided rerun from one never attempted. Bare retry prompts ran about 5 a day after the rule, with no comparable baseline. |
| D1 | Verdicts changed by a forced-dissent rerun | Not measurable: weekly rules audits record a devil's-advocate line per proposed change, but no field records whether it changed the verdict. |
| — | Model and effort routing outcome | No A/B exists. The routing table rests on cost measurements (case study rows 2 and 3), not on measured output quality. |

## Deviations
- The block-reason breakdown was not pre-registered; it was added to explain S1 and is descriptive only.
- S3 was pre-registered as a share of "merges"; one PR can log several pass rows, so it is reported as a share of
  pass-or-override decisions.
- The re-review count (343 units, median 4 rounds) was not pre-registered.
