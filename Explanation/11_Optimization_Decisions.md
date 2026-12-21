# 11 · Optimization Decisions: TestTrust

**Status (2026-12-21):** the decisions that were measured are listed here. The dedicated Phase 8 profiling of the runner (a per-mutant time breakdown) and the measurement of gate v2 were **not done**; both are listed at the end with what exists.

## 1. Runner: decisions taken from measurements

| Decision | The measurement behind it | Effect, as measured |
|---|---|---|
| Mutate `.cpp` files only | Phase 2 probe (`09` P2): a UObject header mutant re-ran UHT and recompiled 4 files (6.7 s) where a `.cpp` mutant compiled 1 (3.6–7.6 s); the gap grows with the number of includers | Every one of the 106 mutants of S6–S8 compiled exactly 1 file |
| Build the editor target, test in `UnrealEditor-Cmd` | Probe: a modular target relinks one module DLL; a packaged game relinks the whole executable (`01b #8`) | Median build 2.0–4.1 s per mutant (`09` S8) |
| `Automation Now` before `RunTests` | Probe: 5.0–5.1 s of every launch was the controller's fixed start delay (`AutomationCommandline.cpp:871`) | "Ready" → "Found N tests" in 0.12–0.19 s in all 15 launches of P4-R |
| The snapshot is not a git checkout | `SourceFileWorkingSet.cs:405–411`: without `.git`, every writable file is in the adaptive-unity working set, so each file compiles alone (`01b #3`) | 1 compile action per mutant in every campaign |
| Stay in editor mode, not `-game` | Probe: `-game` was 1.4 s faster per launch but silently drops `EditorContext`-only tests (`01b #7`) | Rejected: a faster run that skips tests measures the wrong suite |
| One queue job per batch with a time budget | A campaign must not hold the shared queue; the budget is checked before each mutant | 4 of 4 batches inside their timeout (S8); a 240 s budget split the resumed P7-1 campaign into batches (`09` mega-polish) |

**Where the time goes, as far as it was measured:** the test launch, not the build, dominates a `.cpp` mutant on a fast suite: about 2–4 s of build against about 10 s of launch (`09` S8). A finer split (UBT start, compile and link, editor start, tests) was planned for Phase 8 and not done.

**Considered and rejected for now:** mutant schemata (all mutants in one binary, selected by a switch) would remove the per-mutant build, which is already the small part; per-mutant test selection only pays once the tests, not the launch, dominate; ordering mutants by file changes nothing while every mutant compiles one file.

## 2. Gate: what the v1 data said, and gate v2

S5 (`09`) measured the pre-registered v1 gate: it missed SC5 under the interleaved baseline, SC6 at 0.5 and 0.25 ms, and SC7. The options the data pointed to:

| Option | What the S5 data says | Cost | State |
|---|---|---|---|
| k = 3 candidate runs (median of three) | One 20 s run's median moves 0.2–0.7 ms within a batch; a median of three should narrow that **[inferred; not measured]** | 3× the time per decision (about 36 s, inside SC8's 90 s) | **In gate v2** |
| Median only | All 5 interleaved false positives involve the p95. The `TT-median` row of `tt_gate.py evaluate` on the S5 data: 2/32 (6.3%) false positives under (a), but only 12/32 detection at 0.25 ms | A spike on a few percent of the frames becomes invisible | **In gate v2** |
| A second priming run | The first runs after an idle gap were 0.2–0.7 ms faster in batches 1 and 3 | About 15 s per batch | **In gate v2** (`run_bench.py --primes 2`) |
| Longer captures | Untested; the frame-level autocorrelation (H5) limits how much a longer run helps **[unverified]** | Proportional to the length | Not done |

**Gate v2 is implemented and fixed, and not measured.** Its rule, its batch design and its criteria were written into the code (`tt_gate.py`: `K_V2`, `V2_STATS`, `combine`, `candidates_v2`), `01` §6.5 and `02` §7 in commit `85129c3`, before any v2 run. The code is covered by `tt_gate.py selftest`, and the v1 tables are unchanged by the refactoring (`09` mega-polish). Its evaluation batches (about 400 packaged runs) were then **deliberately not run**: the owner narrowed this pass to "builds, works, tests pass". So there is **no v2 result**, and nothing in this project may be read as one. Whoever runs the batches later must leave the parameters as they are; changing them after a first look at the data would make the result worthless.

## 3. Weaknesses a reviewer should know (written 2026-12-21)

- **The gate's headline is a negative result.** v1 does not beat the naive gates; v2 is untested. What the project shows is a measured noise floor and an honest method, not a better gate.
- **The runner's retry rule is only half automatic.** A mutant that ends in *error* is retried by the next batch. `tt_mutate.py queue` stops when a batch leaves as many mutants pending as it found, so if every pending mutant errors, the retry needs a second `queue` or `batch` command (`07`).
- **The mutant generator is a lexer.** It needs whitespace around binary operators and knows nothing about types, so it both misses mutants and produces stillborn ones (`02` §12).
- **Costs are for small suites.** At 14 s per mutant the launch dominates; with a suite that runs for minutes, test selection per mutant becomes the first thing to build (`12`).
