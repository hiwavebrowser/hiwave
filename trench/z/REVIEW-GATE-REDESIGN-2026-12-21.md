# Review and gate redesign: proposal for Monday 2026-12-21

Atlas, written 2026-12-20. This is for Pete to decide. Nothing in it changes until he does.

## The problem, measured

- **Open PRs on 12-20:** 16, aged 25, 26, 13, 10, 3, 2, 2, 2, 1 days and 7 under a day. Pete's 12-19 directive was triggered by PRs sitting for 13 or more days.
- **Gate wall time, last 14 batches (252–265):** median ≈ 80 min, range 43–323 min. RS-PAIR runs after the gate and adds 20–40 min.
  - Slow runs: 253 (250 min), 257 (323 min, 4 RED lines) and 265 (170 min plus a resume and a replay, 10 RED lines).
- **Where gate time goes, summed over those 14 batches:**

  | Stage | Total | Average |
  |---|---|---|
  | headless engine suite | 32,200 s | 19 min each |
  | pscripts | 9,000 s | |
  | parity-capture bank | 5,600 s | |
  | board | 5,000 s | |
  | gate0 warning checks | 4,600 s | |
  | test262 | 3,200 s | |
  | release builds | 3,100 s | |

  The real window (605 checks) runs about 8–10 min. Everything else is under 2,500 s in total.
- **Batch 265, a typical bad day:** cut at about 16:00, landed at 21:17, three cuts.
  - Cut 1 was dropped for a host-name leak.
  - Cut 2 was dropped for #1749, which moved two pages away from Chrome on campaign. That was a real catch.
  - On cut 3, two stops came from the gate tool itself:
    - the board can't accept a ruled mover;
    - editing the batch file breaks resume.
  - Then 1 h waiting behind a c2x-periodic job, then a google.com live-site fluke that needed a replay to clear.
  - **Real regressions caught that day: 1.** Hours spent on tool friction and flukes: about 3.

**Conclusion:** at a median of 80 min, the gate itself isn't the main bottleneck. What slows us down:
1. **Serialization.** One batch at a time, so every PR waits for the whole batch.
2. **R1 latency.** Prometheus is one reviewer, and Argos went silent on 12-19.
3. **All-or-nothing REDs.** One member or one fluke stops all 11.
4. **Gate tool friction** that turns a ruling into hours.

## Proposal

### 1. Merge first, verify after (the main change)
- A PR merges to develop when it has:
  - (a) the reviews its tier requires (section 4);
  - (b) GitHub CI green;
  - (c) a fast pre-merge smoke on an Aftermath lane, target ≤ 15 min: build, the suites for the crates it touches, the app startup test, and the real-window smoke subset.
- The full gate then runs on develop's tip on a schedule. Proposed: 06:00, 14:00 and 22:00 ET, plus whenever 6 or more PRs have merged since the last run. It compares against the last green tip, not against each PR.
- **RED on the tip:** the gate bisects across the merges since the last green run. It already bisects movers per member, so this is the same machinery over landed commits. It then opens a **revert PR** for the culprit. The revert lands on R2 alone. The author fixes forward in a new PR.
- This is how Chrome and most large projects run: post-submit testing, with someone on duty to revert breakage.
- Neon has worked this way since 12-20, minus the scheduled gate. Treat that as the trial.

### 2. Path-to-stage map
- `scripts/gate/paths.toml` maps each changed path to the stages it can affect:
  - docs, tests and scripts → CI only;
  - layout and css → board, campaign, WPT;
  - JS engine → test262 and JS suites;
  - app and UI → startup and the real window;
  - http → RS-PAIR replay.
- The pre-merge smoke and the scheduled gate both read it. Most PRs skip most stages.

### 3. Remove gate-tool friction
- **Rulings file:** `gate-store/rulings/<batch>.toml`. It accepts named board, campaign or anim movers with a reason. It's read on resume, it's not part of the batch fingerprint, and `bank` honours it.
- **Queue priority:** gate jobs go ahead of c2x-periodic and other routine jobs. Routine jobs yield between steps.
- **RS-PAIR:** gates on HAR replay only. The live-site pair becomes report-only, since live flukes cost an hour on 12-19.
- **Per-member builds** (headless at 19 min each) run only when a bisect needs them, not up front.

### 4. Reviews by risk
| Tier | What | Reviews | Pre-merge |
|---|---|---|---|
| T0 | docs, tests only, scripts, pure moves (move-check script clean), switch removal with evidence | one R2 (any independent model) | CI |
| T1 | engine and layout behaviour, perf | R2 + one R1 (Prometheus, Argos or Cursor, whoever is first) | CI + smoke |
| T2 | app and UI, networking, privacy, release defaults | R2 + R1, plus Pete's OK on default flips | CI + smoke + full real window |

The move-only checker and test-name diff the R2 agent wrote this weekend become `scripts/review/movecheck.py` and `testnames.py`. A clean movecheck puts a PR in T0 automatically.

### 5. Measure the queue
A daily digest line: open PRs, oldest PR age, median hours from open to merge (7-day), scheduled-gate result, reverts.

Targets:
- median from open to merge < 24 h;
- no PR older than 5 days without a named blocker;
- reverts < 10 % of merges.

If reverts go over 10 %, tighten the pre-merge smoke instead of bringing back batches.

## What stays
- **Correctness losses are still RED.** They now produce a revert instead of a held batch.
- **Chrome 148 is still the oracle.** Counters still gate, and wall-clock is still report-only.
- **Privacy and name guard:** add "busybee" to the guard's blocklist on Monday.
- **No force-push.** No `git add -A`.
- **Release cuts:** master promotion still requires a green scheduled gate on the exact tip being promoted.

## Order of work (no dates)
1. Rulings file, queue priority, RS-PAIR replay-only. Small changes to the gate tool that pay off at once.
2. `paths.toml` and the pre-merge smoke job.
3. Scheduled tip gate with bisect, plus the revert-PR bot.
4. Tiered review labels and move-check in CI.
5. Queue digest line.

Steps 1–2 can run alongside the current batch flow. Batches end when step 3 is green twice in a row.

## Decisions for Pete
1. Approve merge-first-verify-after (section 1)?
2. Approve the tiers in section 4, including Cursor counting as R1 for T1?
3. Scheduled gate times: 3× a day, or nightly only?

## Amendments approved 2026-12-20 (start Monday 06:00 ET)

1. **Batch PRs end Monday.** Work PRs merge themselves once their reviews pass and the per-PR check is green. The existing gate runs on develop's tip on schedule (06:00, 14:00, 22:00 ET and after every 6 merges). Atlas opens revert PRs by hand until the revert bot (build step 3) exists.
2. **One per-PR check.** The Aftermath smoke (≤15 min) is the only required per-PR check. The GitHub Parity Gate becomes a report on develop's tip, not a per-PR check. Over the last 100 PR runs it took a median of 9 min (p90 14 min), so it was not the main wait; the change removes a second check rather than a slow one.
3. **Long comments.** Keep a 1–3 line "why" inline; move measurement tables, Chrome numbers and bug histories to a notes file under docs/ keyed by a stable ID. A refactor that removes a comment moves it there; R2 checks this.
