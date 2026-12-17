# How the ideas became structure

> **In short.** AI agents build most of the software behind a live business with staff (nearly 380,000 records); I build the checks that keep their work from being trusted before it's proven.
> - Before limiting what AI agents cost, I measured it: 10 sessions out of nearly 4,000 used a third of everything.
> - A second AI now reviews every piece the first one builds: 3,702 problems found and fixed so far.
> - A test passed during a quiet moment and failed under real load; a second check 13 hours later caught it and it was rolled back.
>
> **Lesson:** a check that passed once proves little; every rule here starts from a real failure and reports what happened next.

A live business with staff runs on systems that I design and that AI coding agents mostly build. I write the
rules, the gates and the measurements; the agents write most of the code under them. Each rule below came from a
failure, and each row carries the result that was measured.

This page is the evidence: 15 failures, the rule each one produced, the tool that enforces it, and the measured
result. [`ARCHITECTURE.svg`](ARCHITECTURE.svg) shows how the pieces fit.

## Scale

The systems these agents build and guard hold real operating data. Row counts were read from the live database on
2026-12-11 at 20:01 UTC.

| What | Rows |
|---|---:|
| Metric snapshots | 268,124 |
| Team messages | 48,915 |
| Transactions | 40,832 |
| Bot events | 9,171 |
| Per-shift records | 7,419 |
| Finance audit rows | 2,900 |
| Staff shifts | 1,832 |

## The operator

An outside session profiler counted **7,268 agent sessions** totalling **2,004 hours**, with **up to 21 running
in parallel**. It detected **588 architecture decisions**, the top decision domain it found.

## Ledger

**Kit** says whether the enforcing tool is in this repo now (✅), a candidate for a generic public version (G), or
private only (—). Cells marked *re-measured 12-11* were read again from the live log, ledger or process table on
2026-12-11.

| # | Failure (date) | Rule → tool | Measured result | Kit |
|---|---|---|---|---|
| 1 | 37 mocked tests of the review gate passed while one bad flag made every real review fail (11-02) | Test review tooling end to end against a real scratch repo, not only mocks | The mocks missed it; the second model's re-review caught it | ✅ [codex-review tests](../tools/codex-review/test_codex_review_v1.py) |
| 2 | A guard capped context per prompt, on the belief that many short sessions wasted tokens (09-17) | Measure before you guard → a full tally of 2 months of transcripts | 11.5B tokens: the top 10 sessions were 34%, session startup across 3,984 sessions only 1.7% | — |
| 3 | Output-token cost was blamed on chat text (11-02) | Effort is set per task → an effort policy plus a model routing table | Of 99.2M billed output tokens in 14 days, chat text was about 4% and tool inputs about 32% (estimated from characters) | ✅ [model-routing](../tools/model-routing/settings_v1.json) |
| 4 | An agent told to "poll until stable" wrote its report at 20:47, then kept sleeping past 23:50 while the run's synthesis waited on it (09-30) | Every poller gets an absolute stop time and a max poll count | 3+ hours lost; the run was stopped and only the synthesis was re-run, from the files on disk | — |
| 5 | Concurrent hooks wiped shared state and forked a chain of handoff sessions (09-23/24) | Atomic state writes; the transcript's mtime is the heartbeat | Three defect types (duplicate claimers, forks, root reset) traced to one root cause | — |
| 6 | Pasting a key into a hidden terminal prompt got stuck twice (10-09) | Keys go only through a paste box: hidden dialog → stdin → Keychain, never argv or chat | Not measured as a rate; the tool and its tests ship in this kit | ✅ [key-entry](../tools/key-entry/paste_to_keychain_v1.py) |
| 7 | 218 tool-server processes (load 315) crashed the desktop app's extensions (10-27) | One shared toolbox → a single background gateway | *Re-measured 12-11:* the shared servers run as 1 gateway process with 3 children | G |
| 8 | A password landed in the agent memory store (09-15); an unregistered OAuth token file was printed into a transcript (09-16) | Redact on every turn end; register each new credential store the same day | 4 leaked DB cells scrubbed; the transcript scrubbed from 4 copies to 0 | ✅ [mem_redact](../hooks/mem_redact_v1.py) (G: store registry) |
| 9 | Agent memory was scattered across folders (09-15) | One memory per project; member folders symlink to it | 75 memories routed to project homes, 15 memory folders symlinked | G ([template](../templates/CLAUDE.md.template)) |
| 10 | Open pull requests piled up past what one person could review (rule 10-13) | A WIP limit per project → fleet board + gate before spawning PR work | Recount after parked PRs were excluded by title: 6/5 HOLD → 1/5 ok (10-29) | G ([base gate](../tools/wip-gate/wip_gate_v1.py); title rule private) |
| 11 | Production code had no second reviewer (rule 10-12) | A second model family reviews every production unit once, and again when it changes | First full review: 8 real findings, 3 high. *Re-measured 12-11:* 6,465 findings over 427 units; 3,702 fixed, 777 dismissed, 1,986 open (1,758 medium, batched weekly) | ✅ [codex-review](../tools/codex-review/codex_review_v1.py) |
| 12 | Merges outran reviews (11-02) | A ship gate: review at the head commit, no open high finding, checks green | Hardened over 7 review rounds. *Re-measured 12-11:* 827 gate decisions: 117 pass, 193 blocked, 507 superseded, 10 logged overrides | G |
| 13 | A commit reached a shared repo's main branch before its commit gate passed: the exit code was read after an `echo` reset it (11-02) | Capture the gate's exit code directly (`gate; rc=$?`) and stop before commit | The gate passed when re-run on the pushed files | — |
| 14 | An "idle" notice from another session was read as a skipped job (11-02) | A return rail: cross-session briefs end `RETURN TO:`; a queued job replies `queued behind <x>` | *Re-measured 12-11:* 157 transcripts carry a `RETURN TO:` line (upper bound); `queued behind` has appeared in 0, so the queue reply is still untested | ✅ [return-rail](../conventions/return-rail.md) |
| 15 | One quiet read-back printed PASS while a live service's lock timed out under real load (11-06) | Verify under load: simulate concurrent holders, read live counters at least twice | 8 lock timeouts caught by a second read-back about 13 hours later; the change was rolled back | — |

## What this shows

- **Rules come from measurements, not taste.** Rows 2 and 3 overturned the belief they started from.
- **A gate has to be able to stop things.** Rows 12 and 13 were gates that could be outrun or silently passed;
  both were changed so the gate itself stops the action.
- **A passing check can be the wrong check.** Rows 1 and 15 passed their first check and failed for real: mocks
  instead of the real tool, a quiet moment instead of real load.
- **Open numbers stay on the page.** Row 11's open findings and row 14's untested reply are reported, not hidden.

<details>
<summary><strong>How to check a row: scrubbed source quotes and SHA-256 hashes</strong></summary>

Each quote is a scrubbed copy of a private source line (system and people names replaced in brackets,
shortened with `[…]`). The hash covers the full original line, unscrubbed, so a redacted copy of that line can be
shown on request and checked against the hash here. Rows with figures from more than one line list each line.

| # | Date | Scrubbed quote | SHA-256 of the original line |
|---|---|---|---|
| 1 | 11-02 | "37 mocked tests passed while a `--format=` flag made every `git diff` review fail; only [the second model]'s re-review caught it." | `73504779624c967e9c1bd89369710a322afac1596aec30d5bb224f521c0d28f6` |
| 2a | 09-17 | "Full tally of every local […] transcript (63k responses, 2026-07-17 → 2026-09-17): 11.5B tokens" | `aee0f85f8346f9ca3f62b81cd48a05f854c8a375e9aa3aa8600434d4f51c27ab` |
| 2b | 09-17 | "Concentrated, not fragmented. Top 10 sessions = 34% of all tokens" | `d0951371706bf50a4dcd3ad4fd310be103f91822fd63017586a4d6365ece309b` |
| 2c | 09-17 | "Session startup is negligible. First-response context across all 3,984 sessions = 1.7% of total." | `7afc077f6db32cc1fc3703fb34a2ca756242365a1cc4baf8b0f2f178e06e9ff2` |
| 3 | 11-02 | "99.2M billed output tokens. Chat text about 3.8M (4%), tool inputs about 32M (32%) […] Token figures are chars/3.5 estimates." | `d1df6ab3eefdb497f7817e96f85151cd9ccfb556f7a00c645b20599a3eff7dd2` |
| 4a | 09-30 | "It wrote its report at 20:47 ET." | `d64116560b953b4431e04b7703e46032f64346a7b38a743615b1aab611bfb38c` |
| 4b | 09-30 | "It then kept chaining […] sleeps until 23:50 ET, and was still going." | `a214bf881cd11ca9ccfd7d627973ddd9784952e6d656b5310401189e53da1202` |
| 4c | 09-30 | "The fix was to `TaskStop` the workflow and re-run only the synthesis step […], reading the finished files from disk." | `24f367b275aaabd4bcb08e602fc10d6c81fa938a5c8cd9c657de2467d0577497` |
| 5 | 09-24 | "The […] chain defects (duplicate claimers, forks, root reset) had ONE root cause." | `d24ca344deef33f0d9839f75fc585f30d43f552d5ba738bd942816a6144409d7` |
| 6 | 10-09 | "`security add-generic-password -w` got stuck twice, and [the operator] said 'this always happens'." | `058f9a271c5529789bc8b6dbf781d01cf693b2d5e4311afb43921fe984192e8e` |
| 7 | 10-27 | "load 315 from ~27 sessions × own [tool-server] copies (218 server procs) killed the desktop extensions" | `0db4c26495ce6f1c324016bc73615cbc9ba8864cd2a3d9d1c0c608bc560d3900` |
| 8a | 09-15 | "On 2026-09-15 a [database] password had already landed there from another session […] and was redacted." | `ec0bd66cd501b1b46fff2bd02c1a425afdb5c75aae8e10a950f5c1d32f85979c` |
| 8b | 09-16 | "Fixed by registering it […], running the redactor (4 DB cells) and scrubbing the agent transcript by exact-value replace (4→0)." | `1c253bd142b133ca1737a2f5c83017ff505a0f455b55f163af2192514ab57141` |
| 9 | 09-15 | "memory migration — 75 memories routed to project homes, 15 member/unscoped memory dirs symlinked" | `8df18556edb73cf10167ad905992f5127b75b884c56414c3bc764e0b003bf988` |
| 10 | 10-29 | "WIP gate skips PRs titled HOLD/REPO-ONLY […] 6/5 HOLD → 1/5 ok" | `f83c7e9be0a178624f71ed1c3dcfaf3cbda1093dd7374a200ecba368e7a3604e` |
| 11a | 10-12 | "Built 2026-10-12 at [the operator]'s direction: '[…] make sure every production piece is tested at least once after its initial build'" | `e16725e9610299141be8f5673710626bc0fa5a5633ba6d0dbef1f2906c3a6ef6` |
| 11b | 10-12 | "A full-repo review […] took 156s, used ~257MB, and found 8 real findings (3 high)." | `15afa843ea7e1a960435376f4268373d606e03bdf941a291596835e8ca96c3e1` |
| 12 | 11-02 | "ship_gate round 7: unfinished checks also block --auto […] Stopped after 7 […] rounds" | `6af54956128a7f2abb879b6cd94cc59bf7c93b57dc5c00fc5c2392b11dccaff7` |
| 13 | 11-02 | "My one-off Bash then read `${pipestatus[1]}` after an `echo`, which reset it to 0, so the push continued." | `d203bae3e7883ad6524403788b059a541e4ce350b8ec7dd1e4f9a53f1bcdb19a` |
| 14 | 11-02 | "a session that queues a cross-session job replies `queued behind <what>` ([…] the idle notice read as a skip)" | `6825d2eeb2fe4e878b23a1ba4fb3ca11b1eafbca52b4c11085ec20390a9cfaed` |
| 15 | 11-06 | "A second read-back […] caught it about 13 h later, and the gate was rolled back" | `4e49d8b8096230b045469021517d74e80d0dda7a04e64e55a9755405c2f54f2e` |
| Op | 12-08 | "Agent sessions: 7,268 sessions, 2,004 hours" | `92542851547a622178c8fc6238d928c98dcb838f4afa4ff0cd060188b4d0e6c0` |
| Op | 12-08 | "Parallel agents: Up to 21 running at once" | `8122637979bd1c0cd5165e8a51dd67397cbc7b5bde376f18ef3ddf297442a48d` |
| Op | 12-08 | "Decisions: 588 architecture decisions detected, the top domain" | `5932cc52860aa900358c643981e01705d532a8c59614144a07176a06700e58a6` |

Re-measured cells and the scale table come from live reads on 2026-12-11, not from a private line.
</details>
