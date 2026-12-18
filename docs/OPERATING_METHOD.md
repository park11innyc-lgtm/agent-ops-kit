# Operating Claude Code on purpose

I run coding agents the way a desk runs risk: every action has a stated way to be wrong, a check that does not
belong to the agent that did the work, and a log that can be counted afterwards. This page describes that method,
why each piece exists, and what the logs say it has done. The companion [case study](../case-study/LEDGER.md) lists
the 15 failures the rules came from; [`RESULTS.md`](operating-method/RESULTS.md) has every figure, and
[`PREREG.md`](operating-method/PREREG.md) fixed the metrics before I pulled them.

Scale, from an outside session profiler: 7,268 agent sessions, 2,004 hours, up to 21 running at once.

![The operating loop](operating-method/LOOP.svg)

The loop, in one line: **plan → route → build → independent review → gate → read back → log**, with a failure at
any step going back to the plan instead of to a rerun.

## 1. Plan first, with an outside verifier and a `Fails if` line

**What I do.** Before any work that edits more than one file, touches money, personal data, access or a live
system, or will run unattended, the agent writes a short plan file first: the goal, the pieces it touches, the
steps, one *outside verifier*, and one `Fails if` line. The verifier must sit outside both me and the agent: a
bank or platform line, a live database row, a held-out test. "The tests pass" does not count when the agent wrote
the tests. The `Fails if` line names what would make the result wrong or what must not change, so a reviewer has
something concrete to check against.

**Why.** An outside session profiler found that only 18 of 650 code-changing sessions had started from a plan, and
that 2 of 90 logged decisions had a recorded outcome. Without a written verifier, "done" meant whatever the agent
last saw.

**Evidence.** After the rule went in, plan-first chats rose from 3% to 42% (19 of 45) in the first six days. That
is a direction from a small sample, not an effect size, and I report it that way.

## 2. An independent review gate, then a ship gate

**What I do.** A second model family (Codex) reviews every production unit after it is built, and again whenever
its code changes. Findings go to a ledger with a severity and a status. Critical and high findings are fixed when
they appear; mediums and lows wait for one weekly batch, and every finding ends fixed or dismissed with a written
reason. A unit gets at most eight review rounds, then the remainder is reported, not looped on.

A merge hook stands on top of that. It refuses a merge unless the head commit has a review, the unit has no open
critical or high finding, no check is failing or still running, and the merge is bound to the exact commit that
was checked. For code that touches money or access it also needs an approval at the head commit and a completed
security audit. An override is possible, but it is logged with a reason and printed at the start of every session.

**Why.** Merges outran reviews: the reviewer had looked at commit A while commit B shipped. In another case, 37
mocked tests of the review tool passed while one bad flag made every real review fail. Only the second model's
re-review caught it.

**Evidence.** Across 471 units the reviewer raised 8,612 findings, 2,866 of them critical or high, all after the
building agent had called its work finished. 4,599 were fixed and 992 dismissed with a reason. Fixed ÷ (fixed +
dismissed) is 82%: a rough floor on how often a finding was worth acting on, not proof that each was real. The
null is reported too: 146 units (31%) came back with nothing. The ship gate logged 227 blocks over 159 pull
requests; 63 blocked PRs later passed with no override, and 24 never cleared. The most common block was a merge
not bound to the checked commit (78 rows), which is exactly the A-reviewed, B-shipped failure. 229 critical or
high findings are still open, so the "fix highs now" rule is not fully kept.

## 3. Read back the surface, not the status code

**What I do.** "Done" means I read back what a person actually looks at: the sheet row, the deployed page, the
published bytes, the invite list. An API 200 or a "Published" flag is not evidence. Every finished closing message
carries one `Verified:` line naming what was read back and the result, or `Unverified:` and why. A check that
cannot see something reports "couldn't read it", never "it isn't there".

**Why.** A quiet read-back once printed PASS while a live service's lock timed out under real load. A second
read-back, about 13 hours later, caught 8 lock timeouts, and the change was rolled back. The first check was real;
it was the wrong moment to run it.

**Evidence.** Corrections of the form "you said done, the live surface wasn't" went from 5.5 per 30 days to 0 in
the 30 days to mid-December. Closing messages carrying a `Verified:` or `Unverified:` line rose from 13% to 40%.

## 4. Forced dissent

**What I do.** In any multi-agent review or vote, if every reviewer agrees in the first round, one is re-run as a
devil's advocate before the verdict counts. Data still beats votes. The weekly rules audit applies the same idea
to my own rules: every proposal to loosen or kill a rule carries a dissent line before I see it.

**Why.** Agreement between models that share training data is weak evidence. In one audit a guard looked 91%
false-positive; answering the dissent line showed that the figure came from the guard's first version, and the current
version had 2 real blocks and no false ones outside a test session. The guard stayed.

**Evidence.** Null. The audits record the dissent lines, but nothing records whether a dissent changed a verdict,
so I cannot count how often it mattered.

## 5. Effort and model routing

**What I do.** Each delegation names a model and an effort level, chosen from a routing table by what the task
needs, how reversible it is, what would catch a wrong answer, and whether an attempt has already failed. The
default is the strongest model; the cheap model only gets mechanical work whose output a machine can check.
Quality is never traded for price. A failed step climbs a ladder (strong model at extra-high effort, then the
largest model) instead of being retried as it was. If the top fails, the answer is a workaround plan, never a bare
"blocked".

**Why.** I had blamed output cost on chat text. Measured over 14 days, chat text was about 4% of 99.2M billed
output tokens and tool inputs about 32% (estimated from characters). The lever was effort and what the agent writes
into its tools, not the length of its replies.

**Evidence.** Null on outcomes. There is no A/B of routed against unrouted work; the table rests on cost
measurements and vendor guidance, and I say so.

## 6. Parallel sessions with return rails

**What I do.** Independent work runs in separate sessions, up to 21 at once. Each one owns its files, works on its
own branch or worktree, and touches nothing another session is writing. A session that hands work to another ends
its brief with `RETURN TO: <session>`. The runner's last step is sending back pass/fail counts and a commit hash in
300 words or fewer. A queued job replies `queued behind <x>` at once. Nobody runs a watcher or a poller, and a WIP
gate caps how many pull requests can wait on one human.

**Why.** An agent told to "poll until stable" wrote its report at 20:47, then kept sleeping until past 23:50 while
the rest of the run waited on it. Another time, an "idle" notice from one session was read as a skipped job.

**Evidence.** 157 transcripts carry a `RETURN TO:` line, an upper bound. The `queued behind` reply has appeared 0
times, so that half of the rail is untested.

## 7. Cost and token discipline

**What I do.** Measure before guarding. Hard caps on output: five lines for a closing message, figures first,
detail in a linked file. Reuse scripts instead of regenerating them. Queries aggregate or cap at 200 rows. Sweeps
of more than about 10 fetches go to a subagent that returns 300 words or one table. Every unattended run ends with
one `CLOSEOUT gate=… wrote=… calls=n/cap` line, and it stops at once on an auth or usage-limit error without
writing anything partial.

**Why.** A guard once capped context per prompt on the belief that many short sessions wasted tokens. A full count
of 11.5B tokens showed the top 10 sessions used 34% and session startup only 1.7%. The guard was aimed at the
wrong thing.

**Evidence, including what is not working.** Closing messages within the five-line cap fell from 76% to 69% after
the rules tightened, the wrong direction. Only 18% of unattended runs print the CLOSEOUT line, because most task
prompts predate the rule. Both are on the next batch of fixes.

## The comparison, in one table

There is no randomized control: one operator, one fleet, real work. Each row says what kind of comparison it is.

| What "just prompting" would have done | What the method did | Kind |
|---|---|---|
| Shipped when the building agent said done | 2,866 critical/high findings raised after that point; 2,200 fixed | Counterfactual |
| Merged the reviewed commit's successor | 78 blocks for a merge not bound to the checked commit | Counterfactual |
| Started from no plan | Plan-first chats 3% → 42% (n = 45, six days) | Before/after |
| Trusted the status code | "Done but not live" corrections 5.5 → 0 per 30 days | Before/after |
| — | Dissent impact, routing quality, reruns avoided: not measurable yet | Null |
| — | Five-line cap 76% → 69%; CLOSEOUT line 18% | Wrong way / not working |

## What this is not

It is not a sandbox. The hooks are tripwires for a cooperative but fallible agent, and an agent that can run
arbitrary code can route around a text match. It is not proof that each rule causes its gain: several rules
landed together, and the before/after rows share a period. It is a system whose failures are written down,
counted, and turned into the next rule, and the counting is the part I would defend first.
