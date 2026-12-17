# Pre-registration: intentional operation vs "just prompting"

Committed before any figure below was computed. Written 2026-12-17. One disclosure: two internal reports (a
monthly correction-mining report and an outside session profile) had already been read when this was written;
their figures are cited, not recomputed, and are marked as such.

## What can and cannot be claimed
There is no randomized control: one operator, one fleet, real work. The comparison is therefore one of two kinds,
named per metric:
- **Counterfactual:** what the gate stopped that a plain prompt-and-ship loop would have let through.
- **Before/after:** the same operator's measured behavior before a rule existed and after.

## Metrics (fixed now)
| ID | Metric | Source (raw rows) | Kind |
|---|---|---|---|
| R1 | Review-gate findings by severity; status fixed / dismissed / open | Review ledger, every finding row | Counterfactual |
| R2 | Precision proxy = fixed / (fixed + dismissed), overall and for critical+high | same | Counterfactual |
| R3 | Units reviewed that returned zero findings (the null: review found nothing) | same, every unit row | Null check |
| S1 | Ship-gate decisions: pass / blocked / override | Ship-gate log, every row | Counterfactual |
| S2 | PRs blocked at least once that later passed with no override | same | Counterfactual |
| S3 | Override share of merges (pass + override) | same | Null check |
| P1 | Code-changing chats started from a plan, before vs after the plan-first rule | Cited: session profile, correction-mining report | Before/after |
| V1 | "Reported done but the live surface wasn't" corrections per 30 days, before vs after read-back rules | Cited: correction-mining report | Before/after |
| N1 | Reruns avoided by the vague-retry rule | Not measurable from current logs: reported as a null | — |
| D1 | Verdicts changed by a forced-dissent rerun | Searched for in logs; if no log exists, reported as a null | — |

## Rules
- Every unit and finding row counts; nothing is dropped. Rows that cannot be classified are reported as their own line.
- A null or a metric that moved the wrong way is reported in the same table, not in a footnote.
- Only counts and rates are published: no paths, titles, repo, org or project names.

**Fails if** a metric above is changed after its number is seen without a line under "Deviations" below.

## Deviations
(none yet)
