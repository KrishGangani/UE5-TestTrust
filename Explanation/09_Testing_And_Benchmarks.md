# 09 · Testing And Benchmarks: TestTrust

**Rule:** every check is recorded with its date, its exact command and its result, **including failures**. The functional and benchmark sections of Phases 7–8 are filled in then; results from earlier phases are recorded as they happen.

---

## Phase 2 · P2: what one mutant costs (build-cost probe, 2026-11-21)

**Command** (one queue job): `python -I -u Tools\probe_build_cost.py` through `tools\ue_queue.py run --project P03 --timeout 3600 --idle 900`.
**Target:** a snapshot of UE5-UpdateBudget at commit `c25a996` (its `UpdateBudget\` folder, extracted with `git archive` into `Tools\_work\`), editor target `UpdateBudgetEditor`, Development.
**Not pinned:** the probe ran before the P-core rule; builds are never pinned, and its three test launches measure cost, not performance.
**Raw data:** `Benchmarks/Raw/2026-11-21_013437_buildcost_manifest.json`, plus one console log and one UBT debug log (`-Log=`) per step. Queue job `20261121_011236_300d64`: **ok, exit 0, 152.2 s** wall time for the whole probe.

**Submission note:** the first submission (job `20261121_010324_42bb9f`) failed in 0.1 s: the queue joins its arguments with spaces, so the unquoted script path `D:/UNREAL PORTFOLIO/...` became two arguments. Re-submitted with the command as one pre-quoted string; `tt_mutate.py queue` does the same.

**Builds** (editor target `UpdateBudgetEditor`, Development, MSVC 14.44.35229):

| Step | What changed | UBT total | Compile actions | UHT | Notes |
|---|---|---|---|---|---|
| b0 cold | nothing built yet | **70.2 s** | 14 (19 actions) | ran | Once per campaign; later batches reuse the snapshot's `Intermediate\` |
| b1 no-op | nothing | **1.3 s** | 0 | up to date | UBT's fixed overhead per build |
| b2 game `.cpp` | `UBDemoBrainComponent.cpp`: `<` → `<=` | **7.6 s** | 1 | up to date | `Compile UBDemoBrainComponent.cpp`, `Link UnrealEditor-UpdateBudget.lib/.dll` |
| b3 restore | the same file back | **3.6 s** | 1 | up to date | Recompiled because its timestamp is new (`01b #1`) |
| b4 plugin `.cpp` | `UpdateBudgetSubsystem.cpp`: `!=` → `==` | **4.2 s** | 1 | up to date | Only this file: the plugin's files were out of its unity blob |
| b5 restore | | **4.2 s** | 1 | up to date | |
| b6 UObject header | `UBDemoBrainComponent.h`: default `300.f` → `301.f` | **6.7 s** | **4** | **ran** | Every includer recompiled (`UBDemoBrainComponent`, `UBDemoAgent`, `UBBenchmarkSubsystem`, `UBBaselineDriverSubsystem`) |
| b7 restore | | **6.5 s** | 4 | ran | |

Every build: exit 0. Every build log contains `[Adaptive Build] Excluded from UpdateBudgetCore unity file: BudgetedUpdateComponent.cpp, UpdateBudgetCoreModule.cpp, UpdateBudgetSubsystem.cpp`, and no `git status` line: on the launcher engine, the snapshot (no `.git`) puts every writable file in the working set, as read in `SourceFileWorkingSet.cs:405–411` (`01b #3`). The user-level `BuildConfiguration.xml` is empty, so these are engine defaults.

**Test launches** (`UnrealEditor-Cmd <uproject> -nullrhi -nosound -unattended -nosplash -nopause -traceautostart=0 -ExecCmds="Automation RunTests StartsWith:System.Core.HAL.FileManager;Quit" -ReportExportPath=...`):

| Step | Mode | Wall time | Exit | Report | "Ready to start automation" → "Found 1 automation tests" |
|---|---|---|---|---|---|
| t1 | editor, first launch of the snapshot | **17.3 s** | 0 | 1 succeeded, 0 failed | 5.1 s |
| t2 | editor, warm | **14.8 s** | 0 | 1 succeeded, 0 failed | 5.1 s |
| t3 | `-game` | **13.4 s** | 0 | 1 succeeded, 0 failed | 5.0 s |

**What the numbers say:**
1. **The test launch, not the build, is the main cost** of a `.cpp` mutant on a fast suite: ≈ 4–8 s build + ≈ 15 s launch.
2. **5 s of every launch is a fixed wait** in the automation controller (`DefaultDelayTimer = 5.0f`, `AutomationCommandline.cpp:871`), skipped by `Automation Now` (`:606–609`). The runner uses it (`01b #9`); the saving is measured in P4-R.
3. **`-game` is 1.4 s faster** than the warm editor, but it silently drops `EditorContext`-only tests (`01b #7`), so the runner stays in editor mode.
4. **A header mutant here cost 6.7 s, not minutes,** because this module has four includers. The `.cpp`-only rule stands for scaling and for the inline/template code headers contain (`01b #2`), not because one header mutant is slow in a small module.

**After the run:** the three automation report folders (each with an engine-generated `index.html` whose asset links are absolute) were moved from `Benchmarks\Raw\` into the snapshot's `Saved\ProbeReports\`, because the portfolio link checker walks `Benchmarks\`. The probe and the runner now write reports there directly. The numbers are in the manifest.

## Phase 4 · Foundation checks (2026-11-21)

All seven checks ran as **one queue job**, `Tools\phase4_checks.bat`: job `20261121_011632_7422f2`, **ok, exit 0, 220.1 s**. Before it ran, `Config\DefaultInput.ini` was added and `-ExitAfterSeconds=0` was dropped from `smoke_game.bat` (both learned from a sibling project's log and checked in the 5.8.4 source, `05` A7 and Part C).

| # | Check | Command (from `P03_TestTrust\`) | Result |
|---|---|---|---|
| F-1 | Editor target builds | `Tools\build.bat TestTrustEditor Development` | ✅ Succeeded, UBT total 38.3 s, 20 actions, **0 errors, 0 warnings**. MSVC 14.44.35229, Windows SDK 10.0.22621.0. The sample module compiles against the small `SharedPCH.Core` (it depends on Core only) |
| F-2 | Game target builds | `Tools\build.bat TestTrust Development` | ✅ Succeeded, UBT total 39.9 s, 28 actions, `Link TestTrust.exe` (monolithic), **0 errors, 0 warnings** |
| F-3 | Uncooked game loads the map, all modules present, quits | `Tools\smoke_game.bat` | ✅ Exit 0. `Mounting Project plugin TestTrustProbe`; `TestTrustSample` and `TestTrustProbe` DLLs loaded; `Template_Default` loaded in 0.063 s. **0 errors.** 21 warnings, all `LogEditorDataStorageUI` ("Unable to register widget factory"): engine-side, from running the editor binary in `-game` (UE5-UpdateBudget saw the same). **No `LogEnhancedInput` warning**: `DefaultInput.ini` works |
| F-4 | The sample suite passes in the editor | `Tools\run_tests.bat StartsWith:TestTrust` | ✅ Exit 0. "Found 6 automation tests"; all six `Result={Success}`; `TEST COMPLETE. EXIT CODE: 0`; `index.json`: 6 succeeded, 0 failed, total test duration 0.099 s |
| F-5 | Package a **Development** build | `Tools\package.bat` | ✅ BUILD SUCCESSFUL; BuildCookRun 67.4 s; 526 packages cooked; cook "Success - 0 error(s), 0 warning(s)"; **0 errors, 0 warnings**. Output `Build\Windows\TestTrust.exe` (983 MB staged, git-ignored) |
| F-6 | Packaged build runs without a GPU | `Tools\smoke_packaged.bat nullrhi` | ✅ Exit 0; map loaded in 0.031 s; **0 errors, 0 warnings** |
| F-7 | Packaged build runs on the GPU | `Tools\smoke_packaged.bat gpu` | ✅ Exit 0; D3D12, SM6; **chosen adapter 0 = NVIDIA GeForce RTX 5070 Laptop GPU** (driver 610.47), not the Intel UHD (adapter 1); map loaded in 0.133 s; **0 errors, 0 warnings**. Observation: 32 s passed between the map load and "Preparing to exit" on this first GPU run of a fresh build (a sibling project saw 35 s); not a failure, re-checked in Phase 5 when the workload exists |

**Side effect, then fixed:** the first uncooked run (F-3) made the engine append an `AndroidFileServerEditor` block with a random `SecurityToken` to `Config\DefaultEngine.ini`. Per the portfolio rule of 2026-11-21 the block was deleted and the `AndroidFileServer` plugin disabled in `TestTrust.uproject` (`05` A1, A7). The seven checks were re-run on that configuration: see **Phase 4 · Re-run** below.

## Phase 4 · Re-run after disabling AndroidFileServer

The same seven checks (`Tools\phase4_checks.bat`, one queue job) on the committed configuration: `AndroidFileServer` disabled in the `.uproject`, its generated block removed from `DefaultEngine.ini`, no `-ExitAfterSeconds`. Job `20261121_015125_fbc4d1`: **ok, exit 0, 120.4 s**.

| # | Result |
|---|---|
| F-1 editor build | ✅ Succeeded, UBT total 11.1 s; only `Module.TestTrustProbe.cpp` recompiled and relinked (the plugin list in the `.uproject` changed); **0 errors, 0 warnings** |
| F-2 game build | ✅ Succeeded, 18.6 s; the same file plus `Link TestTrust.exe`; **0 errors, 0 warnings** |
| F-3 uncooked smoke | ✅ Exit 0; **0 errors**; the same 21 engine-side `LogEditorDataStorageUI` warnings and nothing else; no Android File Server line in the log; **`DefaultEngine.ini` was not rewritten** (`git status` clean) |
| F-4 sample tests | ✅ 6 found, `TEST COMPLETE. EXIT CODE: 0` |
| F-5 package | ✅ BUILD SUCCESSFUL, BuildCookRun 59.6 s, cook "Success - 0 error(s), 0 warning(s)" |
| F-6 packaged, no GPU | ✅ Exit 0; map loaded in 0.021 s; **0 errors, 0 warnings** |
| F-7 packaged, GPU | ✅ Exit 0; **chosen adapter 0 = RTX 5070 Laptop GPU**; map loaded in 0.058 s; **0 errors, 0 warnings**; "Preparing to exit" 0.8 s after the map load, so the 32 s of the first GPU run was a first-run cost, not a property of the build |

## Phase 4 · P4-R: runner smoke test on the sample module (M-S)

**Predicted before the run** (from reading the code and the tests, `05` B2–B3):

| Mutant (line in `TTSampleRules.cpp`) | Predicted fate | Why |
|---|---|---|
| 7 AOR `-` → `+` | killed | ArmorSubtracts: 13 ≠ 7 |
| 8 COND `!(Damage < MinDamage)` | killed | ArmorSubtracts: 1 ≠ 7 |
| 8 ROR `<` → `<=` | **survived, equivalent** | Differs only when `Damage == MinDamage`, and then both set it to `MinDamage` |
| 8 ROR `<` → `>=` | killed | ArmorSubtracts: 1 ≠ 7 |
| 10 SDL `Damage = MinDamage;` | killed | NeverBelowMinimum: −3 ≠ 1 |
| 12 COND `!(bCritical)` | killed | ArmorSubtracts: 14 ≠ 7 |
| 14 SDL `Damage *= 2;` | killed | CriticalDoubles: 7 ≠ 14 |
| 14 AOR `*=` → `/=` | killed | CriticalDoubles: 3 ≠ 14 |
| 22 ROR `<=` → `<` | **survived (the deliberate gap)** | No test puts a target exactly at the range |
| 22 ROR `<=` → `>` | killed | InsideAndOutside: both checks flip |
| 22 AOR `*` → `/` | killed | InsideAndOutside: 25 ≤ 1 is false |
| 27 AOR `-` → `+` | killed | CountsDown: 1.25 ≠ 0.75 |
| 28 ROR `>` → `>=` | **survived, equivalent** | Differs only when `Next == 0`, and then both return zero |
| 28 ROR `>` → `<=` | killed | CountsDown: 0 ≠ 0.75 |

**Predicted:** 14 mutants, 11 killed, 3 survived (1 real gap, 2 equivalent), 0 stillborn, 0 error. M1 before review = 11/14 = 78.6%; after the equivalence review = 11/12 = 91.7%.

The prediction was committed (`c18936d`) before the run.

**The run.** Campaign `2026-11-21_014645_mut-sample`: target UE5-TestTrust at `03771bf` (the Phase 4 commit), `TestTrust\`, filter `StartsWith:TestTrust.Sample`. Planned with `tt_mutate.py plan --config Tools\mutation\sample.json`; run with `tt_mutate.py queue --campaign … --batch-seconds 1800`: **one queue job**, `20261121_014653_c65626`, **ok, exit 0, 278.0 s** for the baseline plus all 14 mutants. Test launches pinned to the P-cores (`0xFFFF`); builds unpinned.

*Re-plan before the run:* the campaign was first planned on commit `4decfae`. Before its batch started, that local commit was rewritten as `03771bf` to keep a generated `SecurityToken` out of the repository's history (`05` A1, A7), and the campaign was re-planned in place with `plan --campaign <id>`, which is refused once any result exists. The mutated file and the tests are byte-identical in both commits; the 14 mutants and their ids didn't change.

| Mutant | Line | Change | Predicted | **Result** | Killed by |
|---|---|---|---|---|---|
| `26b8b01f6c` | 7 | AOR `-` → `+` | killed | ✅ **killed** | Damage.ArmorSubtracts, CriticalDoubles, NeverBelowMinimum |
| `ece7912d6a` | 8 | COND `!(Damage < MinDamage)` | killed | ✅ **killed** | the three Damage tests |
| `8125da701a` | 8 | ROR `<` → `<=` | survived, equivalent | ✅ **survived** | — (reviewed: equivalent) |
| `d8920aa447` | 8 | ROR `<` → `>=` | killed | ✅ **killed** | the three Damage tests |
| `c82e2cf751` | 10 | SDL `Damage = MinDamage;` | killed | ✅ **killed** | Damage.NeverBelowMinimum |
| `72300ed28a` | 12 | COND `!(bCritical)` | killed | ✅ **killed** | the three Damage tests |
| `f5019b4aac` | 14 | SDL `Damage *= 2;` | killed | ✅ **killed** | Damage.CriticalDoubles |
| `3b42b988c0` | 14 | AOR `*=` → `/=` | killed | ✅ **killed** | Damage.CriticalDoubles |
| `62c038c366` | 22 | ROR `<=` → `<` | survived (the gap) | ✅ **survived** | — (reviewed: real gap) |
| `249f330409` | 22 | ROR `<=` → `>` | killed | ✅ **killed** | Range.InsideAndOutside |
| `f08f35021c` | 22 | AOR `*` → `/` | killed | ✅ **killed** | Range.InsideAndOutside |
| `6dff9dc6e9` | 27 | AOR `-` → `+` | killed | ✅ **killed** | Cooldown.CountsDown, StopsAtZero |
| `1c78e5d36c` | 28 | ROR `>` → `>=` | survived, equivalent | ✅ **survived** | — (reviewed: equivalent) |
| `1cc079ff12` | 28 | ROR `>` → `<=` | killed | ✅ **killed** | Cooldown.CountsDown, StopsAtZero |

**Outcome: 14 of 14 fates as predicted.** 11 killed, 3 survived, 0 stillborn, 0 timeout, 0 crash, **0 error**. **M1 = 91.7%** (11 of 12) after the review in `Tools\mutation\sample_review.json`; 78.6% before it; M1-naive 78.6% (no stillborn mutants here, so the naive rule changes nothing on this sample). Per operator: ROR 3 killed / 3 survived (all three survivors are relational boundaries, consistent with H2 on a sample built to show it, not evidence for it), AOR 4/0, COND 2/0, SDL 2/0. Report: `Benchmarks\Summaries\2026-11-21_014645_mut-sample_summary.md`.

**Cost:**

| | Median | [min–max] | Notes |
|---|---|---|---|
| Baseline build (cold snapshot) | 49.9 s | — | Once per campaign |
| Baseline test launch | 34.0 s | — | First launch of a fresh snapshot |
| Mutant build | **2.11 s** | [1.95–2.61] | Exactly **1 compile action** per mutant, every time: the snapshot's working-set rule held (`01b #3`). The sample module compiles against the small `SharedPCH.Core` |
| Mutant test launch | **9.95 s** | [9.49–30.55] | The 30.55 s is the first mutant only: "AssetRegistryGather time 24.58 s … NumUncachedFiles 8896", a one-time scan of the fresh snapshot. The other 13: 9.88 s [9.49–11.42] |
| **Mutant total (build + test)** | **12.07 s** | [11.44–33.16] | |
| Batch | 277.9 s | | Baseline + 14 mutants |

**`Automation Now` confirmed:** "Ready to start automation" → "Found N automation tests" took **0.12–0.19 s** in all 15 launches, against **5.0–5.1 s** in the probe without it (`01b #9`).

**Against the targets** (judged in full in S8, across campaigns): SC1 so far: every mutant has a defined fate and 0 errors; the repeat-run half of SC1 is S8. SC3 so far: a 12.1 s median on M-S, within the 60 s target, on a suite of microsecond tests; M-P1 will show the cost on a real suite.

**Found by this run and fixed:**
1. The batch succeeded, but the queue driver then crashed while **printing** the report: the Windows console's cp1252 can't encode `→`. The summary file had been written (UTF-8). Fixed: `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` in `main()`; the report was regenerated without UE.
2. While the batch ran, its manifest already said `stopped: all mutants have a fate`, because the reason was set before the loop. Fixed: the reason is `None` while running and set when the loop ends.
3. Expected but now measured: the first launch on a fresh snapshot pays a one-time asset-registry scan (≈ 25 s here).

## Phase 5 · S1: the probe plugin (2026-11-21)

**First check.** Batch `2026-11-21_032032_s1check` (`Tools\run_checks.py s1`), queue job `20261121_030407_979279`: **ok, exit 0, 120.2 s**.
- Builds: editor target 12.8 s, game target 17.5 s, **0 warnings, 0 errors**.
- Automation tests `StartsWith:TestTrust`: **13 of 13 pass** (the 7 new `TestTrust.Probe.*` tests and the 6 sample tests).
- Packaged Development build: ok.
- Two packaged runs, pinned to `0xFFFF`, 3 s warm-up and 10 s capture: `X10` (1.0 ms injected per frame) and `X0`.

| Check | Expected | `X10` | `X0` |
|---|---|---|---|
| Captured frames, capture finalised | 600, yes | 600, yes | 600, yes |
| `BenchStart` | frame 180 (3 s × 60) | frame 180 | frame 180 |
| `BenchEnd` | after 600 captured frames | after 600 | after 600 |
| `TestTrustProbe/GameThread/Injected` | 1.0 ms per frame in `X10` only | median 1.0003 [1.000–1.94], p95 1.002 | absent |
| `GameThreadTime` median / mean | about +1.0 ms in `X10` | 2.255 / 2.435 ms | 1.325 / 1.418 ms (+0.93 / +1.02) |
| Log errors and warnings | 0 | 0 | 0 |

**Found in this check:** the timing column is `TestTrustProbe/GameThread/Injected` (the thread name is a middle segment), and `BenchStart` is not in the capture it starts (it sits on the frame before the first row); the scripts expected otherwise and were corrected before any gate data (`07`, probe section). Each capture also contains 2 `PSO` events (pipeline-state compilation); they are part of every run alike.

**Audit (after the check).** Code review (medium): PIE support plus `-TTExit` would quit the editor (now Game worlds only); `nan`/`inf` options passed the clamp (now `ClampFinite`); the injection kept spinning after the window; a map change would open a second window; the run tag stopped at a comma. Simplify: no subsystem without `-TTProbe`; `CSV_EVENT_NOLOG` on the last captured frame; one shared test frame loop; the options hold the injection schedule directly. Every fix is listed where it lives in `05` Part E. S2's altitude review later moved the probe's "frames since the end" onto `GFrameCounter` (`05` E2, `06` §16).

**Re-check of the reviewed code.** The fixes were built and run again inside S2's check job (batch `2026-11-21_040556_s2check`, queue job `20261121_034607_ca7fdd`, **ok, exit 0, 179.8 s**; the plugin doesn't depend on the game module, so the combined build checks it as it is committed here): both builds **0 warnings**, **13 of 13 tests pass**, and the same two runs again give 600 frames, `BenchStart` on frame 180, `BenchEnd` on frame 780 after 600 captured frames, 0 log errors or warnings, `Injected` median 1.000 ms [1.000–1.348], and `GameThreadTime` median 2.363 vs 1.306 ms (+1.06), mean 2.483 vs 1.406 ms (+1.08).

## Phase 5 · S2: the workload, determinism and calibration (2026-11-21)

**The check.** Batch `2026-11-21_040556_s2check` (`Tools\run_checks.py s2`), queue job `20261121_034607_ca7fdd`: **ok, exit 0, 179.8 s**. Both builds **0 warnings, 0 errors**; **13 of 13** tests pass; packaged build ok; the two S1 runs again (S1 above); then five packaged runs with N = 1,000 agents, seed 1, 3 s warm-up and 10 s capture, pinned to `0xFFFF`. Every run: 600 frames, finalised, `BenchEnd` present, 0 log errors or warnings.

**Calibration** (`02` §7 fixed W = 128 iterations from UE5-UpdateBudget; S2 checks it on this workload before any gate data):

| Run | `-TTWork` | `GameThreadTime` median [p95] | `FrameTime` median | `RenderThreadTime` median | `GPUTime` median |
|---|---|---|---|---|---|
| `W128_r0_prime` (first run after packaging) | 128 | 5.306 [7.006] ms | 5.303 ms | 3.101 ms | 3.036 ms |
| `W64` | 64 | 4.361 [5.367] ms | 4.399 ms | 3.546 ms | 3.144 ms |
| `W128` | 128 | 5.776 [7.359] ms | 5.795 ms | 3.438 ms | 3.055 ms |
| `W256` | 256 | 8.006 [8.801] ms | 8.008 ms | 2.996 ms | 2.886 ms |
| `W128_repeat` (no `-TTWork`: the class default) | 128 | 5.917 [7.123] ms | 5.940 ms | 3.515 ms | 2.947 ms |

- **Chosen: W = 128, unchanged.** The frame is game-thread bound (`FrameTime` within 0.03 ms of `GameThreadTime`), with about 2.3 ms between the game thread and the render thread, so an injected game-thread cost lands one for one in the frame. W = 64 is also game-thread bound, but only about 0.8 ms above the render thread. At 5.8 ms the injected sizes are 4.3%, 8.6% and 17% of the game thread.
- **The compute step scales as expected:** +64 iterations cost about 1.4 ms; +128 cost about 2.2 ms.
- `W128_repeat` left out `-TTWork`; its metadata says `ttwork 128`, so the class-default path works.
- **A first look at run-to-run noise** (three runs, so only a hint): the W = 128 medians were 5.306, 5.776 and 5.917 ms. The first run after packaging was about 0.5 ms faster than the next two, which were 0.14 ms apart. Its cause is not known yet **[unverified]**. S4's stored baseline and interleaved batches measure the spread properly, and every batch starts with a discarded priming run.
- Each run took 6–10 s of wall time for 13 s of world time: the fixed step runs faster than real time when a frame takes less than 16.7 ms.

**Determinism** (packaged build, five runs, three different compute sizes):
- **Start-position hash `0x7F189215` in all five runs.** Spawning 1,000 agents took 36.7–47.2 ms, during the warm-up.
- **End-state hash `0x5CA911B4`, with 329 state changes, in all five runs.** The hash covers location, rotation and state changes, not the compute step's result, so W = 64, 128 and 256 agree too: the compute step changes the cost, not the behaviour.
- Every end-state line was logged at world time 13.016667 s, which is frame 781, the first frame after `BenchEnd` on frame 780. So the report is outside the capture. In this build the workload ticked before the probe in that frame (its line comes before the probe's `BenchEnd on frame 780` line); `GFrameCounter` makes the frame the same in either order (`05` F3).
- **In the editor:** batch `2026-11-21_041111_s2editorcheck` (`run_checks.py s2editor`), queue job `20261121_035052_81920c`: **ok, exit 0, 99.4 s** (no-op builds, 13 of 13 tests, package, then two uncooked runs in the editor's `-game -nullrhi` mode, same seed). Start-position hash `0x7F189215`, the same as packaged, and end-state hash `0xA11AE791` with 329 state changes in **both** runs.
- **Deterministic within each build, not bit-identical across builds.** The editor's end state differs from the packaged build's `0x5CA911B4`, although the start positions and the 329 state changes agree. The editor runs modular DLLs, built differently from the monolithic packaged game, and the per-frame trigonometry and transform maths can round differently in the last bits between such builds **[inferred; which component differs was not isolated]**. The gate only ever compares packaged runs with packaged runs, so this doesn't affect it; it is a limit of the determinism claim.

**Audit (before the commit).** Code review (medium): no subsystem without `-TTAgents` (`ShouldCreateSubsystem`); the compute-step value in the metadata is the one actually used, also from the class default; the hash covers rotation and state changes, not only positions; the end-of-run report stays out of the capture. Simplify (4 reviewers): one options struct with the resolved compute value instead of a sentinel plus a second member; one `bEndReported` flag; the camera radius computed once; an unused getter removed. Altitude: `IsCaptureDone()` moved onto `GFrameCounter` in the probe, instead of a three-state counter in the workload (`05` E2, F3). Skipped: caching the probe subsystem and the player controller (tens of nanoseconds per frame); spawning at the start position directly (warm-up only); `bAutoManageActiveCameraTarget` instead of re-applying the view target (a behaviour change with no measured benefit). Reuse: nothing to change.

## Phase 5 · S3: the gate tools, end to end on one short real batch (2026-11-21)

**Self-tests:** `csv_stats.py --selftest` OK (percentiles, summary and events against hand-worked values); `tt_gate.py selftest` ok (robust limit, Mann–Whitney, the four rules, the evaluation tally, the reference fallback, SC5 on fewer than 30 runs).

**The smoke batches.** These test the pipeline only, not the gate: short runs (3 s warm-up, 10 s capture, 600 frames), far too few to judge SC5–SC7. The parameters were fixed before them (`02` §7), and nothing was changed after them.

| Batch | Queue job | What | Result |
|---|---|---|---|
| `2026-11-21_045922_s3smoke-stored` | `20261121_041405_eb9e39`, ok, 44.5 s | priming + 3 × `X0` | 4 of 4 valid; `GameThreadTime` median 4.98–5.03 ms; start and end-state hashes equal in all runs |
| `2026-11-21_052824_s3smoke-eval` | `20261121_050006_fcba62`, ok, 178.8 s | priming + 4 rounds × `X0`/`X025`/`X05`/`X10`, rotated | 17 of 17 valid; every config in every position once; `Injected` median exactly 0.250 / 0.500 / 1.000 ms; `GameThreadTime` medians: `X0` 4.85–4.95, `X025` 5.17–5.37, `X05` 5.32–5.54, `X10` 5.83–5.99 ms |

Every run was pinned (`0xFFFF`) and took 7.1–8.6 s of wall time from launch to exit.

**End to end:** `tt_gate.py evaluate --stored <smoke-stored> --batches <smoke-eval>` wrote `Benchmarks\Summaries\2026-11-21_052824_s3smoke_gate_evaluation.md` in 0.33 s, with both conditions, all four rules and the criteria rows. It correctly reports **SC5 not met: 4 unchanged runs, not ≥ 30**. Its detection rows (TT 4/4 at every size) are counts on 4 short runs, not a result. `tt_gate.py decide` on one smoke run printed both statistics against their limits, gave `pass` with exit 0 in 0.08 s, and gave a clear error with exit 1 for a run name that doesn't exist.

**Audit (before the commit).**
- **Code review (medium), 9 findings, all fixed:**
  - SC5 passed on any number of runs; it now needs ≥ 30.
  - N1/N3 judged fewer runs than TT/N2, so SC7 compared different denominators; now every rule judges the same runs.
  - A baseline could contain injected runs; it must now be `X0` only, with at least 3 runs.
  - The interleaved baseline is 7–8 runs, not m = 10; this is now stated in `02` §7 before the data.
  - A crashed run's stub CSV stopped the batch; it is now recorded as an invalid run.
  - An unknown P-core mask meant an unpinned batch; the batch is now refused.
  - `decide` gives a clear error for a missing run and leaves the candidate out of its own baseline.
  - The stored-baseline size is checked.
  - The docs described a `start /affinity` launch for `run_bench.py`; `01` §7 now describes `pin_self`.
- **Simplify (4 reviewers):**
  - One `GATE_ARGS` and one set of packaged paths in `tt_common.py`, shared by `run_checks.py` and `run_bench.py`.
  - The columns come from `csv_stats.DEFAULT_COLUMNS`.
  - Validity has one definition (`problems()` also judges the exit code: altitude).
  - One `judge()` per condition, one `counts()` lookup, and constants instead of repeated literals.
  - Unused parameters and a dead branch removed.
  - Efficiency: nothing material. N3 costs about 1.2 ms per call; the whole evaluation of 128 runs is estimated at about 3 s, mostly CSV loading.

## Phase 5 · S4: gate data, captured before any evaluation (2026-11-21)

Protocol of `01` §7 and `02` §7, unchanged: packaged Development, `-deterministic -FPS=60`, 1280×720 windowed, `-novsync`, N = 1,000 agents, W = 128, seed 1, **5 s warm-up + 20 s capture (1,200 frames)**, every run pinned to `0xFFFF`, one discarded priming run per batch, 3 s cool-down between runs. The rule parameters were fixed in code before these batches (`tt_gate.py`, `02` §7) and were not changed afterwards.

| Batch | Queue job (ok, exit 0) | Ran | Runs | Valid |
|---|---|---|---|---|
| `2026-11-21_050350_gate-stored` (stored baseline) | `20261121_041601_dd3a68`, 159.3 s | 05:03–05:06 | priming + 10 × `X0` | 11 of 11 |
| `2026-11-21_053701_gate-eval1` | `20261121_050715_faa5e5`, 496.3 s | 05:37–05:45 | priming + 8 rounds × 4 configs | 33 of 33 |
| `2026-11-21_054518_gate-eval2` | `20261121_050715_f24f53`, 519.7 s | 05:45–05:54 | the same | 33 of 33 |
| `2026-11-21_055612_gate-eval3` | `20261121_050723_bbcc56`, 495.8 s | 05:56–06:04 | the same | 33 of 33 |
| `2026-11-21_060429_gate-eval4` | `20261121_050723_b75a3a`, 497.3 s | 06:04–06:13 | the same | 33 of 33 |

- **143 of 143 runs valid**, about 36 minutes of queue time.
- **Determinism held in every run:** start hash `0x7F189215` and end-state hash `0x2C812651` (612 state changes, at 25 s of world time) in all 143.
- The stored baseline was captured **31 minutes before** the first evaluation batch, with other projects' jobs in between. Batches 2 and 4 started within a second of batches 1 and 3 ended; batches 1 and 3 followed other projects' jobs.

`GameThreadTime` per-run median, median across the runs of each config [min–max], in ms:

| Batch | `X0` | `X025` | `X05` | `X10` |
|---|---|---|---|---|
| stored | 5.236 [4.853–5.480] | | | |
| eval 1 | 5.361 [4.949–5.674] | 5.665 [4.982–5.897] | 5.859 [5.346–6.242] | 6.248 [5.970–6.744] |
| eval 2 | 5.508 [5.400–5.938] | 5.788 [5.628–7.590] | 6.045 [5.806–8.141] | 6.374 [6.230–6.656] |
| eval 3 | 5.350 [4.823–5.498] | 5.588 [5.412–5.812] | 5.830 [5.588–5.993] | 6.300 [6.107–6.393] |
| eval 4 | 5.395 [5.279–5.478] | 5.569 [5.479–5.839] | 5.825 [5.718–5.853] | 6.258 [6.128–6.341] |

**Two things the raw data shows before any rule:**
- **Within a batch, unchanged runs spread over 0.2–0.7 ms**, which is as large as the smallest injected size (0.25 ms).
- **The first measured run after a pause is faster.** In batches 1 and 3, which followed other projects' jobs, the runs of round 1 were 0.2–0.7 ms below their config's batch median, most of all the first ones (`X0` 4.95 and 4.82 ms, against batch medians of 5.36 and 5.35). Batches 2 and 4 started on an already busy machine and show no such dip. S2's first run after packaging was also 0.5 ms faster. The likely cause is thermal or clock state after an idle gap **[inferred]**. The single priming run doesn't remove it.

## Phase 5 · S5: gate evaluation, SC5–SC8 and H3–H5 (2026-11-21)

`tt_gate.py evaluate --stored <gate-stored> --batches <gate-eval1..4> --label 2026-11-21_s5` (4.1 s) → `Benchmarks\Summaries\2026-11-21_s5_gate_evaluation.md`. Counts are flagged / judged runs.

| Rule | (a) interleaved: `X0` FP | `X025` | `X05` | `X10` | (b) stored: `X0` FP | `X025` | `X05` | `X10` |
|---|---|---|---|---|---|---|---|---|
| **TT** | **5/32 (15.6%)** | 18/32 (56%) | 30/32 (94%) | 32/32 | **1/32 (3.1%)** | 13/32 (41%) | 28/32 (88%) | 32/32 |
| N1 (+5% mean `FrameTime`) | 3/32 (9%) | 12/32 (38%) | 29/32 (91%) | 32/32 | 4/32 (12%) | 22/32 (69%) | 30/32 (94%) | 32/32 |
| N2 (mean + 2 sd) | 2/32 (6%) | 9/32 (28%) | 22/32 (69%) | 32/32 | 7/32 (22%) | 23/32 (72%) | 30/32 (94%) | 32/32 |
| N3 (frame-level Mann–Whitney) | 15/32 (47%) | 31/32 (97%) | 32/32 | 32/32 | 29/32 (91%) | 30/32 (94%) | 32/32 | 32/32 |

**Success criteria, as measured against the targets fixed in `01` §6.4:**

| # | Target | (a) interleaved | (b) stored |
|---|---|---|---|
| SC5 false positives | ≤ 5% of ≥ 30 unchanged runs | ❌ **not met**: 15.6% (5/32) | ✅ met: 3.1% (1/32) |
| SC6 detection 1.0 ms | 100% | ✅ 100% | ✅ 100% |
| SC6 detection 0.5 ms | ≥ 95% | ❌ 93.8% | ❌ 87.5% |
| SC6 detection 0.25 ms | ≥ 80% | ❌ 56.2% | ❌ 40.6% |
| SC7 better than N1–N3 | FP ≤ and detection ≥ every naive rule | ❌ TT has more false positives than N1 and N2 | ❌ TT has the fewest false positives, but detects less than N1 and N2 at 0.25 and 0.5 ms |
| SC8 fast enough | ≤ 90 s per decision | ✅ **about 12 s**: one run takes 11.1–16.3 s from launch to exit (median 12.2 s), `decide` 0.08 s | |

The M-P1 mutation batches' wall times (SC8's second part): 687.7 s (S6) and 656.9 s (S7).

**Honest reading:** the TestTrust gate is **not** the better gate that SC5–SC7 asked for. It is reliable at 1.0 ms (17% of the frame's game-thread time), nearly reliable at 0.5 ms, and not reliable at 0.25 ms (4.3%), on either baseline. Its false-positive rate meets the target only against the stored baseline.

**Why** (analysis of the same data; the verdict above stands as measured):
- **The interleaved false positives come from the p95.** All 5 `X0` flags under (a) involve the p95 statistic (3 p95 only, 2 both). Seven runs give a tight median and MAD, and a single run's p95 (its slowest 60 frames) moves more than that. The stored batch's p95 values spread more (6.09–7.03 ms), which made its p95 limit wide (7.86 ms). That is why (b) has fewer false positives and less detection.
- **The noise floor is the same size as the smallest regression.** Within one batch the `X0` medians spread over 0.2–0.7 ms. One 20 s run can't separate a 0.25 ms shift from that with a 3-sigma rule.
- **Exploratory re-counts, not results.** These choices were not fixed before the data, so they can't change a verdict. They only show the size of the effects:
  - A median-only TT gives (a) 2/32 false positives (6.3%) with 12/32 detection at 0.25 ms, and (b) the same as now.
  - Leaving out each batch's round 1 (the post-pause dip) gives (a) 3/28 (10.7%), (b) 1/28.
  - Neither variant reaches SC5a and SC6 together. A real change would need its own pre-registered batch (`11`).

**Hypotheses:**
- **H3 (naive checks are noise-dominated): supported, and it limits TT too.**
  - N1 flags 9–12% of unchanged runs and misses 62% of 0.25 ms regressions with the interleaved reference.
  - N2 flags 22% against the stored baseline.
  - Every rule is limited by the same spread; TT trades between false positives and detection, and doesn't escape it.
- **H4 (stored baselines drift and raise the false-positive rate): the drift is real, the effect depends on the rule.**
  - The evaluation batches' `X0` level was 0.11–0.27 ms above the stored batch's.
  - With the stored baseline, the false-positive rate rose for N1 (9 → 12%), N2 (6 → 22%) and N3 (47 → 91%), but fell for TT (16 → 3%), because the stored batch's own spread widened TT's limits.
- **H5 (frames are not independent samples): strongly supported.** The frame-level test flags 47% (interleaved) and 91% (stored) of unchanged runs at a nominal α of 5%: thousands of autocorrelated frames are not thousands of samples.

## Phase 5 · S6: UE5-UpdateBudget "before" (M-P1, 2026-11-21)

**Order note:** S6–S8 need only the runner, so they were queued at the start of Phase 5, while S1 was being written, to use the machine's queue time; their order relative to S1–S5 doesn't affect any result. S6 was captured **before** any new test existed (`03` rule: baselines before the new thing).

**The run.** Campaign `2026-11-21_025734_mut-updatebudget`: UE5-UpdateBudget at **`b890bc6`** (its step S4: `FUpdateBudgetScheduler` and 8 automation tests), `UpdateBudget\`, mutating only `Plugins/UpdateBudgetCore/Source/UpdateBudgetCore/Private/UpdateBudgetScheduler.cpp`, filter `StartsWith:UpdateBudget.Scheduler`. Config `Tools\mutation\updatebudget.json`. **One queue job**, `20261121_025744_764736`: **ok, exit 0, 687.9 s** for the baseline and 39 mutants. UE5-UpdateBudget's repository was only read (`git rev-parse`, `git archive` on the commit).

**Baseline:** cold build 36.7 s; 8 tests, 0 failed, test launch 17.1 s.

**Fates:** 24 killed, **11 crash**, 4 survived, 0 stillborn, 0 timeout, **0 error**.
- **Every crash is a genuine detection, not infrastructure:** 9 engine-log `Assertion failed: (Index >= 0) & (Index < ArrayNum)` (`Core/Public/Containers/Array.h:1339`) and 2 `EXCEPTION_ACCESS_VIOLATION`, all from off-by-one loop bounds (`<` → `<=` on lines 31, 47, 52), a deleted initialisation (lines 17, 30, 33) or an inverted loop condition. A test run that crashes has failed, so crashes count as killed (`02` §9).

**Survivors and review** (`Tools\mutation\updatebudget_review.json`):

| Id | Line | Change | Verdict |
|---|---|---|---|
| `fbd237213c` | 42 | tie-break `A < B` → `A <= B` | **equivalent**: indices are unique, so the two differ only when the sort compares an element with itself, which `Algo::IntroSort` never does (selection sort compares distinct positions, `Core/Public/Algo/IntroSort.h:70`; the partition loops exclude the pivot, `:98–99`; heap sort compares distinct nodes **[inferred]**) |
| `0072839e65` | 47 | `Deadline < NextFrameTime` → `<=` | **real gap**: no test has a deadline exactly at the next frame time |
| `84989a4f35` | 56 | `SpentMs + Predicted > BudgetMs` → `>=` | **real gap**: no update ever exactly fills the remaining budget |
| `60ff682b30` | 70 | `bOverBudget = SpentMs > BudgetMs` → `>=` | **real gap**: no frame spends exactly the budget |

**Score:** **M1 = 92.1%** (35 of 38) after the review; 89.7% (35 of 39) before it; M1-naive 89.7% (no stillborn mutants).

**What it says about the hypotheses** (one suite, so evidence, not proof):
- **H2 (boundaries are under-tested): supported.** All 4 survivors are relational-operator boundary shifts: 4 of 19 ROR mutants survived, against 0 of 20 others (AOR 3/3, LCR 4/4, COND 2/2, SDL 11/11 killed).
- **H1 (weak oracles): supported in its boundary form.** Every survivor sits on a line that every test executes; the suite runs the code but never checks the exact boundary.
- **H6 (cost): rejected for this suite.** Median 14.1 s per mutant [13.2–60.8]: build 4.1 s [3.8–7.5] with exactly **1 compile action** every time (the plugin's file came out of its unity blob, `01b #3`), test launch 9.9 s [9.4–56.7].

**The 56.7 s outlier** (mutant `3569416fdb`, killed) was infrastructure, not the mutant: that editor launch had to start the shared Zen storage server ("Launching executable … zenserver", then about 31 s of "Waiting for ZenServer to be ready", and 10 s of shader-type setup), because no Zen server was running at that moment. Its tests themselves took 0.8 s. The cost is reported as measured.

**Report:** `Benchmarks\Summaries\2026-11-21_025734_mut-updatebudget_summary.md`.


## Phase 5 · S7: UE5-UpdateBudget "after" (M-P1 + survivor tests, 2026-11-21)

**What changed:** only the tests. `Tools\mutation\patches\updatebudget_boundary_tests.patch` adds three automation tests to UE5-UpdateBudget's `UpdateBudgetSchedulerTests.cpp` at `b890bc6`, one per real gap that S6 found (`05` H1). The patch is applied to this project's snapshot only (`tt_mutate.py apply_patches`, `05` H2); UE5-UpdateBudget's repository was only read. Config `Tools\mutation\updatebudget_after.json` = the S6 config plus `"patches"`, so the 39 mutants and their ids are identical and the S6 review applies unchanged.

**The run.** Campaign `2026-11-21_031329_mut-updatebudget`, queue job `20261121_031339_a69cc4`: **ok, exit 0, 657.1 s**. The manifest records the patch's SHA-256 (`38b3f333…`) and its target file.

**Baseline:** cold build 51.3 s; **11 tests** (8 + 3), 0 failed, test launch 16.5 s. The three new tests pass on the unmutated scheduler, so they encode its current behaviour, not a change to it.

**Fates:** 27 killed, 11 crash, **1 survived**, 0 stillborn, 0 timeout, 0 error. Compared mutant by mutant with S6, exactly three fates changed, all **survived → killed**, each by the test written for it:

| Id | Line | Change | Killed by |
|---|---|---|---|
| `0072839e65` | 47 | `Deadline < NextFrameTime` → `<=` | `DeadlineAtNextFrameIsOptional` |
| `84989a4f35` | 56 | `SpentMs + Predicted > BudgetMs` → `>=` | `ExactFitStillRuns` and `ExactlyOnBudgetIsNotOverBudget` |
| `60ff682b30` | 70 | `bOverBudget = SpentMs > BudgetMs` → `>=` | `ExactlyOnBudgetIsNotOverBudget` |

The remaining survivor is `fbd237213c`, the tie-break already reviewed as **equivalent** in S6.

**Score:** **M1 = 100.0%** (38 of 38) after the review; 97.4% (38 of 39) before it; M1-naive 97.4%. **SC4 met:** M1-after ≥ 90%, and the one remaining survivor is classified (equivalent, with its reason). Before → after: **92.1% → 100.0%**.

**Cost:** median 14.0 s per mutant [13.5–20.0]: build 4.0 s [3.8–7.8], 1 compile action every time; test launch 10.0 s [9.6–12.1]. Three more tests added no measurable time: the launch, not the tests, dominates (`01b #8`).

**What it says:** the survivor list was directly actionable. Each real gap needed one short test with exact binary-fraction inputs (0.25 ms, 0.5 ms) so the boundary is hit without rounding, and each test killed its mutant. This is one suite, so it is an example, not a general claim.

**The patch is offered to UE5-UpdateBudget's owner** as `Tools\mutation\patches\updatebudget_boundary_tests.patch` (apply with `git apply --ignore-whitespace` in that repository); it is not committed there by this project.

**Audit (after the run, before the commit).** The reviews changed only how the runner applies a patch, not the patch or the campaign:
- **Code review (medium):** 7 findings. Fixed: git's own error text is kept when a patch fails; an inherited `GIT_DIR`/`GIT_WORK_TREE` is cleared; targets come from `git apply --numstat -z` (the regex cut paths at spaces and missed deletions); a self-test for the patch path; the `.gitattributes` comment, which wrongly called the patch CRLF. Documented: `--ignore-whitespace` stays, because the patch is LF and the snapshot CRLF (`05` H1). Skipped: asserting the run order in `ExactFitStillRuns` would change the measured patch; the order is covered by `DeadlineOrder` and `BudgetCutOff`.
- **Simplify (4 reviewers):** one `content()` helper instead of a repeated expression, each `numstat` record split once, a dead assignment removed, the self-test's patch file next to its folder (no temp folder), `GIT_DIR` cleared once in `main()` (altitude: it affects every git call, not only the patch). Reuse and efficiency: nothing to change.
- **Re-verified with the final code:** `tt_mutate.py selftest` ok (also with `GIT_DIR` set to this repository); the patch re-applied to a copy of the S6 snapshot's test file gives the same SHA-256, the same target, and a byte-identical file to the one the campaign measured.

**Report:** `Benchmarks\Summaries\2026-11-21_031329_mut-updatebudget_summary.md`.


## Phase 5 · S8: repeatability (SC1) and cost (SC3), 2026-11-21

**The repeat.** Campaign `2026-11-21_031347_mut-sample`, queue job `20261121_031356_4cd6c6`: **ok, exit 0, 239.0 s**. Config `Tools\mutation\sample_repeat.json`: the Phase 4 smoke test's `sample.json` with its commit pinned to `03771bf` (`sample.json` says `HEAD`, which has moved on), so the same 14 mutants and ids; a new campaign folder from a fresh snapshot. Baseline: 6 tests, 0 failed.

**SC1 (the runner is trustworthy): met.**
- **Same fate for 14 of 14 mutants (100%)** as `2026-11-21_014645_mut-sample`: 11 killed, 3 survived in both, and every killed mutant was killed by the same failing tests.
- **0 error** in both campaigns (and in S6 and S7).
- The unmutated snapshot built and passed before every batch of all four campaigns (the runner refuses to start a batch otherwise).

**SC3 (cost per mutant): met.**

| Campaign | Mutants | Median build + test | Range | Median build | Compile actions |
|---|---|---|---|---|---|
| `014645_mut-sample` (P4-R) | 14 | 12.1 s | 11.4–33.2 | 2.1 s | 1 each |
| `031347_mut-sample` (S8) | 14 | 11.8 s | 11.5–12.2 | 2.0 s | 1 each |
| `025734_mut-updatebudget` (S6) | 39 | 14.1 s | 13.1–60.8 | 4.1 s | 1 each |
| `031329_mut-updatebudget` (S7) | 39 | 14.0 s | 13.5–20.0 | 4.0 s | 1 each |
| **All** | **106** | **13.9 s** | 11.4–60.8 | | |

- Median **13.9 s** per `.cpp` mutant, against the 60 s target. Both long outliers are test launches, not builds: 60.8 s in S6 was an editor launch that had to start the shared Zen storage server (S6 above); 33.2 s in P4-R was the first mutant of that batch (launch 30.6 s, build 2.6 s): the one-time asset-registry scan of a fresh snapshot, 24.58 s (`AssetRegistryGather time 24.5826s` in that mutant's kept engine log, `Benchmarks\Raw\2026-11-21_014645_mut-sample\26b8b01f6c_a1_engine.log`, as P4-R above already says). *Corrected 2026-12-21: this line used to call the cause unrecorded; the log was there.*
- **4 of 4 batches (100%)** finished inside their queue timeout, every one with "all mutants have a fate".

**H6 (each mutant costs a full C++ rebuild and an editor start): the rebuild half is rejected, the editor-start half holds.** For `.cpp` mutants in a game module (M-S) and a plugin module (M-P1), every mutant compiled exactly one file (2–4 s); the editor launch (about 10 s) is real and sets the floor. Across 106 mutants that is about 14 s each, practical for suites of this size.


## Phase 5 · Rule 12: batch-script exit codes (2026-11-21)

**The bug (portfolio brief §2 rule 12, found by a sibling project):** under `cmd /c`, a chain step written as `call step.bat || exit /b` can exit with 0 after a failure. `Tools\phase4_checks.bat` used that form, and the queue starts it as `cmd /c "...\phase4_checks.bat"` (its `history.jsonl` records the bare script path).

**Reproduced here** (throwaway scripts, outside the repository): a step that returns 3, or −1 as a crash would, run through the old chain:

| Started as | Old chain (`\|\| exit /b`) | New chain (`if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%`) | A one-command wrapper (`call X` then `exit /b %ERRORLEVEL%`) |
|---|---|---|---|
| `cmd /c script.bat` (the queue's form) | **0** for both; the chain does stop | 3 and 4294967295 (−1) | 3 and 4294967295 |
| `cmd /c call script.bat` (`run_checks.py`, `tt_mutate.py`) | 3 and 4294967295 | 3 and 4294967295 | 3 and 4294967295 |

**Fixed:** `phase4_checks.bat` now checks `%ERRORLEVEL%` after every step. `smoke_packaged.bat` now launches the real game executable rather than the bootstrap, so its exit code is the game's own.

**Were past results false passes? No.**
- **Phase 4 checks** (jobs `20261121_011632_7422f2` and `20261121_015125_fbc4d1`): in both queue logs every step F-1 to F-7 printed `exit=0` itself, and the chain reached `all checks passed`. The broken path only matters after a failing step, and no step failed. The steps' own evidence agrees: both builds `Result: Succeeded`; package `BUILD SUCCESSFUL` and `AutomationTool exiting with ExitCode=0`; F-3, F-4, F-6 and F-7 were judged from their own logs, as recorded above (0 errors; `TEST COMPLETE. EXIT CODE: 0`).
- **The other `.bat` files** (`build.bat`, `package.bat`, `run_tests.bat`, `smoke_game.bat`, `smoke_packaged.bat`) are one command followed by `exit /b %ERRORLEVEL%`, which passes the code through in both forms (table above).
- **The step checks** (`run_checks.py`) start each script as `cmd /d /c call ...`, the safe form. They also judge builds by `Result: Succeeded`, tests by `index.json` and packaging by `BUILD SUCCESSFUL`, not by the exit code alone.
- **The mutation runner** (`tt_mutate.py`): builds run as `cmd /d /c call <engine Build.bat>` (safe form), tests through `tt_common.pinned()`, whose `& exit !errorlevel!` passes 3 and −1 through (re-checked now: 3 → 3, −1 → 4294967295, 0 → 0; `01b #14`). A cross-check of all four campaigns found no false pass:
  - All 110 build logs (4 baselines and 106 mutant builds) contain `Result: Succeeded`, which matches every recorded build exit 0 and the 0 stillborn mutants.
  - Each mutant's engine log matches its fate: 11 survivors with `TEST COMPLETE. EXIT CODE: 0`, 73 kills with `EXIT CODE: -1`, and 22 crashes with no `TEST COMPLETE` line.
  - Even a falsely zero test exit couldn't turn a failing run into a survivor: the fate also needs `index.json` to report every test passed (`02` §4.1).
- **The game's own exit code:** the probe quits with `RequestExit(false, …)`, which on Windows drops any code (brief rule 12). The gate never needs a failure code from the game: a run is judged valid on its capture and log as well as exit 0 (`05` G1), and a crash still ends non-zero.


## Phase 6 · Explanation pass (2026-11-21)

Two read-only audits against the code and the engine, then the fixes:
- **Docs against code:** 22 stale statements in 02 and 04–07 corrected (for example a removed getter in `04` §13, "Game and PIE" for the probe in `07`, six tests where there are thirteen in `06` §3, a k = 3 option that doesn't exist in `02` §7), and every file and non-trivial function that 05 had not explained is now covered (rows marked *Phase 6*; new `05` D7 for the other campaign configs).
- **Engine citations:** 183 `file:line` references in 01b and 05–07 re-checked against the 5.8.4 source: 172 exact; 11 corrected (small line drifts, one range that missed its member, and `Build.bat`'s lock described as machine-wide when it is per user and per install).
- **Three small code changes the pass found:**
  - `tt_common.sanitize()` existed but nothing called it. Every manifest is now written by `tt_common.write_json()`: sanitised (the user profile path in all three spellings, including JSON's doubled backslashes) and atomic. `run_checks.py` gained the atomic write it lacked; the summary's environment block is sanitised too. Checked: a test file with the profile path in each spelling comes out with none.
  - `tt_mutants.py`'s command line read files with universal newlines, so on a CRLF file it printed ids that differ from the campaign's. It now reads them as the runner does (`newline=""`); run on the P4-R snapshot, it prints the three reviewed ids.
  - Self-tests after the changes: `tt_mutants`, `tt_mutate`, `csv_stats` and `tt_gate` all ok.
- **`08` written:** where every log is, how to read a mutant's fate from its logs, reproducing one mutant by hand, the gate's validity reasons and capture contents, profiling the workload (`stat unit`, Insights), and the runner's own failure modes.


## Phase 7 · Edge cases and stability: the plan and the prediction (written before any run)

**Code (commit `82f8901`):** the edge-case sample `TTSampleEdgeCases` and its two tests, the test that closes the Phase 4 gap (`Range.ExactlyAtLimit`), the runner's crash self-test and the `restore()` byte comparison (`05` B4, D4). Code check before any campaign: batch `2026-11-21_082400_s1check`, queue job ok: both builds **0 warnings**, **16 of 16 tests pass** (the 13 before plus `Edge.TotalPrice`, `Edge.TicksToDrain`, `Range.ExactlyAtLimit`), package ok, the two probe runs as in S1.

**P7-1. Every fate on a real build, the closed gap, and interrupted batches** (`Tools\mutation\sample_p7.json`: both `.cpp` files of the sample module at `82f8901`, filter `StartsWith:TestTrust.Sample`, all six operators).

| File | Mutants | Predicted |
|---|---|---|
| `TTSampleRules.cpp` (unchanged since `03771bf`, so the same 14 ids) | 14 | 12 killed: the 11 of P4-R, plus `62c038c366` (`<=` → `<` in `IsInRange`), now killed by `Range.ExactlyAtLimit`. 2 survived, `8125da701a` and `1c78e5d36c`: both reviewed as equivalent in P4-R |
| `TTSampleEdgeCases.cpp` | 8 | 2 **stillborn** (`*` → `/`, `+` → `-` on `FTTSampleMoney`); 2 **timeout** (`-=` → `+=`, delete `Remaining -= Step;`); 4 killed (`>` → `>=`, `>` → `<=`, the inverted `while`, delete `++Ticks;`) |
| **Total** | **22** | 16 killed, 2 timeout, 2 stillborn, 2 survived (equivalent), 0 crash, 0 error. M1 = 18/18 = **100%** after the review, 18/20 = 90% before it; M1-naive = 20/22 = 90.9% |

How it is run, to test interruption and resumption on real builds:
1. **Killed mid-campaign:** `tt_mutate.py batch` as a queue job with `--timeout 150`, so the queue's watchdog kills the whole process tree part-way through, which is the same as a crash or a power cut for the runner. Predicted: the manifest still loads; the killed batch has no stop reason; every mutant that finished has its fate; at most one target file is left mutated.
2. **Resumed in short batches:** `tt_mutate.py queue --batch-seconds 240`. Predicted: several batches, each but the last stopping with "time budget reached"; the first of them restores the file the kill left mutated; the mutant that was running when the kill came is run again; the final fates match the table above.

**P7-2. A target that doesn't build** (`edge_broken.json`: the edge file at `82f8901` plus `patches\edge_broken_build.patch`, which adds an `#error` line). Predicted: `batch` exits **3**, "baseline not green", **0 mutants run**, and every mutant keeps no fate.

**P7-3. A suite that isn't green** (`edge_red_suite.json`: `patches\edge_red_suite.patch` changes one expected value to 851). Predicted: the baseline builds, 1 of its tests fails, `batch` exits **3**, 0 mutants run.

**Without Unreal** (in `tt_mutate.py selftest`): crash recovery with a killed child process (`05` D4), the patch path, the snapshot safety test.


## Phase 7 · Results (2026-11-21; stopped early by owner direction)

The plan above was cut short. The owner ended the project after P7-2 and P7-3, and the queued resume of P7-1 was cancelled. Only what actually ran is reported.

- **P7-1 run 1, killed on purpose** (campaign `2026-11-21_082645_mut-sample-p7`). The queue watchdog killed the job at 150 s, which for the runner is the same as a crash. The state it left, recorded before anything could touch it:
  - the manifest still loads, and no `.tmp` file was left;
  - the killed batch has `stopped: null`;
  - the two finished mutants kept their fates: both `TotalPrice` AOR mutants are **stillborn** as predicted (builds 1.6 s and 1.5 s that failed to compile);
  - the third mutant was mid-run, and its file, `TTSampleEdgeCases.cpp`, was left mutated in the snapshot.
- **P7-1 resume: not measured.** The batch that would restore that file and finish the other 20 mutants was cancelled, so the predicted real-build **timeout** fates and the closed gap's kill were never observed. Restore-then-resume after a kill is covered only by `crash_selftest` (a child process killed with `os._exit`, no Unreal), which passes. *(Update 2026-12-21: the resume was run and finished in the mega-polish pass, MP-1 below.)*
- **P7-2, a target that doesn't build** (`2026-11-21_082647_mut-edge-broken`, queue job `20261121_082714_98aaea`), **as predicted:** the baseline build failed (`fatal error C1189: #error`), `batch` exited **3** ("baseline not green"), and **0 of 8** mutants ran.
- **P7-3, a suite that isn't green** (`2026-11-21_082650_mut-edge-red-suite`, queue job `20261121_082714_61fcc3`), **as predicted:**
  - the baseline built, and 1 of its 2 tests failed (`Expected ... to be 851, but it was 850`);
  - `batch` exited **3**, and **0** mutants ran;
  - the editor's exit code for the failed suite was **255**: `RequestExitWithStatus` takes a `uint8` (`Runtime/Core/Public/GenericPlatform/GenericPlatformMisc.h:1096`), so −1 arrives as 255. That is still non-zero, so it is still classified correctly.

## Final check (2026-11-21)

One queue job, `20261121_102254_179903`: **ok, exit 0, 31.9 s**.
- Editor and game targets: `Result: Succeeded`, with no compiler warnings in the log.
- Automation tests `StartsWith:TestTrust`: **16 of 16 pass** (`TEST COMPLETE. EXIT CODE: 0`).
- Python self-tests: `tt_mutants`, `tt_mutate` (classification, scores, snapshot safety, patch path, crash recovery), `csv_stats` and `tt_gate` all ok.

## Success criteria: final status (existing data only)

| # | Target (`01` §6.4) | Result | Evidence |
|---|---|---|---|
| SC1 | Every mutant gets a defined fate (0 error); a repeat gives the same fate for 100% | ✅ **met**: 0 errors in all campaigns; 14 of 14 mutants had the same fate on repeat | S8 |
| SC2 | 0 files written in any target repository | ✅ **met** by construction (`git archive` of a commit object; read-only git) and by the snapshot self-test; UE5-UpdateBudget was only read | P4-R, S6, S7 |
| SC3 | Median ≤ 60 s per `.cpp` mutant; 100% of batches inside their timeout | ✅ **met**: 13.9 s median over 106 mutants; 4 of 4 batches | S8 |
| SC4 | Tests written from survivors raise M1 to ≥ 90% | ✅ **met**: 92.1% → 100% on UE5-UpdateBudget's scheduler | S6, S7 |
| SC5 | TT false positives ≤ 5% of ≥ 30 unchanged runs, (a) and (b) | ❌ **not met** under (a): 15.6%. ✅ met under (b): 3.1% | S5 |
| SC6 | Detection 100% / ≥ 95% / ≥ 80% at 1.0 / 0.5 / 0.25 ms | ✅ at 1.0 ms; ❌ 93.8% / 87.5% at 0.5 ms; ❌ 56.2% / 40.6% at 0.25 ms | S5 |
| SC7 | TT no worse than N1, N2, N3 on every rate | ❌ **not met** under either baseline | S5 |
| SC8 | One decision ≤ 90 s | ✅ **met**: about 12 s | S5 |
| Phase 7 | Real-build timeout fates; resume after a real kill | *(2026-11-21: not measured.)* ✅ **measured on 2026-12-21**: mega-polish pass, MP-1 | below |
| Gate v2 | k = 3, median only, two priming runs | **not measured.** Implemented and fixed before data on 2026-12-21 (`85129c3`); its batches were not run | mega-polish pass, MP-3 |


---

## Mega-polish pass (2026-12-21): what was open at v1, what was closed, what was left

The project was closed early on 2026-11-21. This is the list of everything that was cut, left unmeasured, untested or marked unverified at that point, gathered from this file, `03`, `11`, `12` and the README.

**Scope.** While this pass was running, the owner narrowed it to a minimal goal: the project builds clean, its logic and its tests are correct, and the tests pass. Items that are not needed for that were stopped where they stood. They are marked **left open** below, and none of them has a result.

| # | Open at v1 | State after this pass |
|---|---|---|
| MP-1 | P7-1 never finished: the resume after a real kill, the real-build **timeout** fates and the kill of the closed range gap were never observed | ✅ **closed**: the interrupted campaign was resumed as it was left and finished (below) |
| MP-2 | Two edge cases of `03` Phase 7 never ran: a file that changed since planning, and a filter that matches no test | ✅ **closed without Unreal** by two self-tests (below). A real campaign with an empty filter was not run |
| MP-3 | **Gate v2** (k = 3, median only, two priming runs) was designed and never measured | **Left open.** The rule, its batch design and its criteria are fixed in code and docs (commit `85129c3`) and covered by self-tests; its evaluation batches were **not run**. There is no v2 result |
| MP-4 | The spiky-injection exploratory batch of `01` §8 and `03` Phase 8 never ran | **Left open.** `run_bench.py` has the two spiky configurations, and four short runs of one of them passed the pipeline test below; the exploratory batch itself was not run |
| MP-5 | Where a mutant's seconds go (UBT overhead, compile and link, editor start, tests) was never broken down | **Left open** |
| MP-6 | "Longer captures: untested **[unverified]**" (`11`) | **Left open**, still marked |
| MP-7 | Three notes marked unverified or inferred: the cause of the first-run dip after a pause (S4); the 33.2 s first mutant of P4-R, which S8 called unrecorded; `restore()`'s CRLF fix, inferred because no campaign had two batches | **One closed:** the 33.2 s mutant's engine log was kept and shows the 24.58 s asset-registry scan (S8 corrected). The other two stay as marked: the resumed campaign's later batches recompiled the edge file once at their start, but that is the expected recompile of a file the previous batch's last mutant had just restored, so it says nothing about the CRLF case |
| MP-8 | Phase 9 (code review) was never written up | **Partly closed:** a manual read of the runner, the gate tools, the probe and the workload. It found one real bug (the stop reason, below); the weaknesses are in `07` and `11` §3. No C++ change was needed |
| MP-9 | `11` was a stub; the README, `03`, `12` and `Benchmarks\README.md` described a cut project | ✅ rewritten to this state |
| MP-10 | The last build and test check was a month old | ✅ **closed** (below) |
| — | The demo video | Not part of this pass; made later in Stage B (media section at the end of this file) |

### MP-10 · The code as committed: builds, tests, package, packaged runs

One queue job, `20261221_125236_eed9f9` (`Tools\run_checks.py s1`): **ok, exit 0, 230.1 s**. Batch `2026-12-21_125631_s1check`.

| Check | Result |
|---|---|
| Editor target `TestTrustEditor`, Development | `Result: Succeeded`, UBT total 47.38 s (a real compile, not a no-op), **0 compiler warnings, 0 errors** |
| Game target `TestTrust`, Development | `Result: Succeeded`, UBT total 34.30 s, **0 warnings, 0 errors** |
| Automation tests `StartsWith:TestTrust` | **16 of 16 pass**, 0 failed, 0 not run; exit 0 |
| Package (Development) | `BUILD SUCCESSFUL`; cook "Success - 0 error(s), 0 warning(s)" |
| Packaged run `X10` (3 s + 10 s, 1.0 ms injected) | exit 0; 600 frames, finalised; `BenchStart` on frame 180, `BenchEnd` on frame 780; `Injected` median 1.0006 ms [1.0002–1.3261]; 0 log errors, 0 warnings. It was the first run of the fresh package and took 35.9 s of wall time (the first-run cost seen in F-7) |
| Packaged run `X0` | exit 0; 600 frames; `BenchStart` 180, `BenchEnd` 780; no `Injected` column; 0 log errors, 0 warnings; 6.7 s |

`GameThreadTime` median was 2.793 ms (`X10`) against 1.251 ms (`X0`), a difference of 1.54 ms where S1 measured 0.93 and 1.06 ms. One pair of 10 s runs on an empty map, with `X10` as the first run after packaging: it is recorded as measured and proves only that the window and the injector work. **No C++ file was changed in this pass**, so this is the build of the committed tree.

### The changed gate scripts, end to end on one short real batch

`run_bench.py` (`--primes`, the spiky configurations) and `tt_gate.py` (the v2 code path) were changed before the scope was narrowed, so they were tested on real runs: batch `2026-12-21_130836_polish-smoke`, queue job `20261221_130059_147fdd`, **ok, exit 0, 114.5 s**. `run_bench.py --configs X0,S4E16 --rounds 4 --primes 2 --warmup 3 --capture 10`, on the package built by the check above.

- **10 of 10 runs valid** (600 frames each, finalised, `BenchEnd` present, 0 log errors), pinned to `0xFFFF`.
- Two priming runs, named `…_X0_r0_prime` and `…_X0_r0_prime2`, both recorded as `priming: true`.
- The spiky runs' command lines end with `-TTInjectMs=4.0 -TTInjectEvery=16`; the standard ones are as in v1. `Injected` mean 0.247 ms in all four spiky runs (4 ms on 37 or 38 of 600 frames), median 0.
- What the spike does to one run, as four short runs show it (not a rate): the p95 was 8.95–9.18 ms against 5.86–6.66 ms unchanged, while the medians overlap (5.07–5.34 against 5.03–5.27 ms).
- **Determinism across a rebuild:** start hash `0x7F189215` and end-state hash `0x5CA911B4` (329 state changes) in all 10 runs: the same values as S2's packaged 10 s runs in November, from a package rebuilt today from the same source.
- `tt_gate.py decide` with three run names printed "median of 3 runs" and a verdict; with two names it refused; with a baseline manifest that contains injected runs it refused.
- `tt_gate.py evaluate --k 1` and `--k 3` each wrote a report (`Benchmarks\Summaries\2026-12-21_130836_polish-smoke-k1_gate_evaluation.md`, `…-k3_…`), N3 included (it read the captures). **These are pipeline tests, not gate results:** 4 runs or 1 decision per configuration, with 10 s captures judged against November's 20 s stored baseline.

### MP-1 · P7-1 resumed after the real kill

**The state it was resumed from** (left on 2026-11-21 by the queue's kill at 150 s, checked again before the resume): batch 1 has no stop reason; 2 mutants have fates (both stillborn); `TTSampleEdgeCases.cpp` in the snapshot still held the third mutant, `while (!(Remaining > 0.0f))`, and differed from its pristine copy on that one line.

**The resume:** `tt_mutate.py queue --campaign 2026-11-21_082645_mut-sample-p7 --batch-seconds 240`. Every batch ran the batch code as committed at `7d0b964` (only self-test code had been added in the working tree; the stop-reason fix of MP-2 came after the last batch). The prediction is the one written on 2026-11-21 (above), unchanged.

| Batch | Queue job | Baseline | Mutants run | Stop reason | Wall time |
|---|---|---|---|---|---|
| 1 (2026-11-21) | killed by the queue at 150 s | green, 9 tests | 2 (both stillborn) | none (killed) | — |
| 2 | `20261221_125050_44c9cf`, ok | green, 9 tests; test run 43.5 s (cause not investigated), so the test timeout was 3 × 43.5 = 130.6 s | 3: the mutant the kill interrupted (`23640b83ec`) run again first, then `c295d47fff`, `e49c2b7dc3` | time budget reached | 323.7 s |
| 3 | `20261221_125614_f33b0e`, ok | green, 9 tests, 8.1 s; test timeout 120 s | 2 | time budget reached | 255.4 s |
| 4 | `20261221_130438_2ab7a7`, ok | green, 9 tests, 8.1 s | 15 | all mutants have a fate | 161.0 s |

Report: [`Summaries/2026-11-21_082645_mut-sample-p7_summary.md`](../Benchmarks/Summaries/2026-11-21_082645_mut-sample-p7_summary.md).

**Result against the prediction:**

| | Predicted (2026-11-21) | Measured |
|---|---|---|
| Fates | 16 killed, 2 timeout, 2 stillborn, 2 survived (equivalent), 0 crash, 0 error | **14 killed, 4 timeout**, 2 stillborn, 2 survived (the two reviewed as equivalent in P4-R), 0 crash, **0 error** |
| M1 after review / before / naive | 100% / 90% / 90.9% | **100%** (18 of 18) / **90.0%** / **90.9%**: as predicted, because a *timeout* counts as detected |
| The closed gap `62c038c366` (`<=` → `<` in `IsInRange`) | killed by `Range.ExactlyAtLimit` | ✅ **killed** |
| Resume after the real kill | the first batch restores the left-over file and reruns the interrupted mutant | ✅ batch 2's baseline built and passed 9 of 9 on the restored file, and `23640b83ec` was the first mutant it ran |
| Batches split by the budget | several, each but the last "time budget reached" | ✅ 3 batches, the last one "all mutants have a fate" |

- **Two fates differ from the prediction.** `>` → `<=` (`e49c2b7dc3`) and the inverted `while` (`23640b83ec`) were predicted *killed* and came out *timeout* (130.8 s each). The first check of `Edge.TicksToDrain` fails, but `TestEqual` goes on, and the second case `(0.0, 0.25)` then never leaves the loop. The prediction was wrong; the scores are not affected. Explained in `05` B4 and `07`.
- **The budget can be overrun by one mutant.** Batches 2 and 3 ran 323.7 s and 255.4 s on a 240 s budget: the runner checks the budget before each mutant with the median cost of the mutants already run, and a *timeout* mutant costs about 120–131 s. Batches 2–4 stayed well inside their queue timeout (budget + 1,200 s); batch 1 was killed on purpose, so it is not counted for SC3.
- **SC1:** this campaign also ended with 0 *error* fates.

### MP-2 · Two refusals as self-tests, and the bug the second one found

`tt_mutate.py selftest` gained `refusal_selftest` (`05` D4). Both cases run `batch` in a child process with Unreal replaced by fakes, on a one-file CRLF project:

| Case | What must happen | Result |
|---|---|---|
| The filter matches no test (the baseline reports 0 tests) | `batch` exits 3 with "baseline not green", the mutant is never attempted, the file is untouched | ✅ |
| The file changed since planning (the pristine copy no longer has the mutant's text at its offsets) | The mutant is never built (`build_s` 0); it becomes an *error* with the reason kept; the next batch retries it once; a third batch runs nothing; the file stays as the pristine copy | ✅ for the fates. ❌ **for the stop reasons, which were the wrong way round** |

**The bug:** batch 1 (the error has one attempt left) recorded "remaining mutants are errors with no attempts left", and batches 2 and 3 (no attempt left) recorded "all mutants have a fate". The code tested `not pending()`, and `pending()` is empty exactly when the errors are out of attempts. No fate and no score was affected, and no campaign so far had an *error* fate, so no committed manifest carries a wrong reason. **Fixed** with `stop_reason()`: "errors left to retry in the next batch", "remaining mutants are errors with no attempts left", or "all mutants have a fate" only when no mutant is an error. The self-test now checks the reasons of its three batches in order (retry, no attempts left, no attempts left); `crash_selftest` still checks "all mutants have a fate". Applied after the P7-1 campaign had finished, so every batch of that campaign ran the same runner.

**A weakness found on the way and not fixed** (`07`): `tt_mutate.py queue` stops when a batch leaves as many mutants pending as it found, so when every pending mutant errors, the retry needs one more `queue` command.

**Self-tests after the last change:** `tt_mutants.py --selftest`, `csv_stats.py --selftest`, `tt_gate.py selftest` and `tt_mutate.py selftest` (classification, scores, snapshot safety, patch path, crash recovery, refusals): all ok.

### Final check after the last change (2026-12-21)

One queue job, `20261221_133010_18b403` (`Tools\run_checks.py s1`): **ok, exit 0, 94.8 s**. Batch `2026-12-21_133514_s1check`. Only Python and docs changed after MP-10, so both targets were "Target is up to date": this confirms the tree that compiled for real in MP-10, not a new compile.

| Check | Result |
|---|---|
| Editor and game targets, Development | `Result: Succeeded`, **0 compiler warnings, 0 errors** |
| Automation tests `StartsWith:TestTrust` | **16 of 16** `Result={Success}`, 0 failed, 0 not run; `TEST COMPLETE. EXIT CODE: 0` |
| Package (Development) | `BUILD SUCCESSFUL`; cook "Success - 0 error(s), 0 warning(s)" |
| Packaged runs `X10` and `X0` (3 s + 10 s) | exit 0; 600 frames each, finalised; 0 log errors, 0 warnings; `Injected` median 1.0004 ms in `X10` |

### Gate v2: the plan and the prediction (written before any v2 run; **the batches were then not run**)

*Status: everything in this section was committed as `85129c3` before any v2 data could exist. The owner then narrowed the pass, and none of the batches below was submitted. The predictions are untested. The section stays as the pre-registration for whoever runs the batches; the parameters must not be changed before that.*

**What is fixed, and where:** `01` §6.5 (criteria), `02` §7 (every parameter), `Tools\tt_gate.py` (`K_V2`, `V2_STATS`, `combine`, `candidates_v2`) and `Tools\run_bench.py` (`--primes`). This text, the code and those sections are committed together before the first v2 batch is submitted; the commit hash is recorded with the results.

**How the code was checked without v2 data:**
- `tt_gate.py selftest` (synthetic runs with a known answer, `05` G2).
- The v1 tables are unchanged by the refactoring: `evaluate` on the S5 batches gives the same counts for TT, N1, N2 and N3 in both conditions as the v1 script at `7d0b964`, cell by cell.
- The new `TT-median` row reproduces the exploratory re-count already printed in S5 above: (a) 2/32 false positives, 12/32 at 0.25 ms; (b) 1/32, 13/32.
- The k = 3 code path was run once on the four v1 batches as a pipeline test. They have 8 rounds, so only rounds 1–3 and 4–6 form decisions: 8 per configuration, with one priming run and 5–8 baseline runs, which is not the v2 protocol. It gave TT 0/8 false positives under both baselines and 4/8 (a) and 3/8 (b) at 0.25 ms. **No v2 parameter was changed after seeing it**; it is the basis of the prediction below, not a result.

**The batches** (the same packaged build for all of them: the one produced by today's check job, MP-10; every batch is its own queue job, so other projects' jobs run in between, as in v1):

| Batch label | Command | Runs |
|---|---|---|
| `gate2-stored` | `run_bench.py --configs X0 --rounds 10 --primes 2` | 2 priming + 10 × `X0` |
| `gate2-eval1` … `gate2-eval8` | `run_bench.py --configs X0,X025,X05,X10 --rounds 12 --primes 2` | 2 priming + 48 each: 96 runs and 32 decisions per configuration in total |
| `spiky` (exploratory, MP-4) | `run_bench.py --configs X0,X025,S4E16,S8E64 --rounds 8 --primes 2` | 2 priming + 32: 8 runs per configuration |

Everything else is the v1 protocol unchanged: N = 1,000, W = 128, seed 1, 5 s warm-up, 20 s capture, 3 s cool-down, pinned to `0xFFFF`.

**Evaluation commands** (fixed now):
- v2: `tt_gate.py evaluate --k 3 --stored <gate2-stored> --batches <gate2-eval1..8> --label <date>_v2`.
- Replication of v1 on the new runs: the same command with `--k 1` and label `<date>_v2runs-k1`. It also prints `TT-median`, so the effects of dropping the p95 and of three runs can be read separately. It does not change any v1 verdict.
- Spiky: `tt_gate.py evaluate --k 1 --stored <gate2-stored> --batches <spiky> --label <date>_spiky`.

**Prediction:**

| Criterion | Prediction | Why |
|---|---|---|
| SC5-v2 (false positives ≤ 5%) | **met** under (a) and (b): 0–1 of 32 | The v1 false positives came from the p95, which v2 doesn't use, and a median of three removes single odd runs |
| SC6-v2 at 1.0 ms | **met**, 32/32 | v1 already had 100% |
| SC6-v2 at 0.5 ms | **uncertain**, 28–32 of 32; met only if at most one decision is missed | v1 single runs: 88–94% |
| SC6-v2 at 0.25 ms | **not met**: about half | 0.25 ms is about the size of the 3 × MAD limit when unchanged runs spread over 0.2–0.7 ms; three runs narrow the candidate, not the baseline's spread |
| SC7-v2 | **not met** | With no false-positive problem left, the naive rules' lower limits will still flag more of the 0.25 ms runs |
| SC8-v2 (≤ 90 s) | **met**: about 40 s | Three runs of about 12 s plus the analysis |
| Two priming runs | The round-1 dip of v1 batches 1 and 3 becomes smaller, not zero | It looked like machine state after an idle gap, which two short runs only partly change |
| Spiky batch | `S4E16` (6.25% of frames): flagged by v1's p95 half in most runs and by `TT-median` in few. `S8E64` (1.6% of frames): missed by both | The p95 moves only when more than 5% of the frames are slow; the median moves only with the typical frame |

---

## Stage B · Showcase media (2026-12-21; media only, no result changed)

The Showcase scene, its renders and its real-time recording (05 Part N and Part S, 08 §9). **Nothing in this section is a result of the project:** no bench map, bench config, bench script output or bench package was changed, and every number in the media is copied from S5–S8 above. This section lists every Unreal job that made the media, what was checked, and what was not done as planned.

**Code changed for the media.** `ATTShowcaseDirector` (new, game module, 05 Part N; one CSV column added after the first probe), `Tools\package.bat` (one line: the bench package now names its map, 05 S7), `.gitignore` (the art, the generated Showcase content and `Build_Showcase\`), and the scripts in `Tools\showcase\` plus the shared `fetch_assets.py`, `annotate.py`, `fiverr_kit.py` and the fonts. `TestTrust.uproject` and `TestTrust\Config\` are unchanged.

### Every Unreal job (machine-wide queue, `tools\ue_queue.py`)

| Job | Label | Result |
|---|---|---|
| `20261221_151551_e0b7bc` | Build editor (adds `ATTShowcaseDirector`) | ok, 13.6 s |
| `20261221_152038_9e988b` | Build editor (director: upright props, post-physics tick) | ok, 5.5 s |
| `20261221_152427_fa88e8` | Import the CC0 art (Interchange) | ok, 46.7 s |
| `20261221_152651_c526be` | Build the scene map | **failed**, 7.8 s: `fine_grained_wood` has no `_diff_` map (07) |
| `20261221_152712_0d6ad4` | Build the scene map | ok, 9.5 s |
| `20261221_152918_743581` | Build cameras, sequences, presets | ok, 6.7 s |
| `20261221_153410_317e65`, `153422_64dae5`, `153738_4befa5`, `153913_ba26fc`, `154411_2a2ffd` | Scene and sequence rebuilds while the look was tuned on previews | ok, 9.7–52.8 s each |
| `20261221_154504_05ce7c` | 4K timing test: S2 at `CFG_Final` (4 samples) | **stopped by hand** after 24 frames (339.7 s, shown as failed): 6.9 s per 4K frame, too slow for the budget |
| `20261221_155054_de59e7` | 4K S5 at `CFG_FinalFast` (2 samples) | ok, 609.3 s, 150 frames |
| `20261221_155210_3003ad` | Package `Build_Showcase` (live map only) | ok, 97.8 s; cook 0 errors, 0 warnings |
| `20261221_160258_84db1c` | Gameplay probe 1 (CSV) | ok, 367.4 s (08 §9) |
| `20261221_161203_d49a58` | Package `Build_Showcase` (director CSV column) | ok, 61.9 s; `Result: Succeeded`, cook 0 errors, 0 warnings |
| `20261221_161309_b3880c` | Gameplay probe 2 (virtual shadow maps) | ok, 166.8 s |
| `20261221_161624_f97785` | Gameplay probe 3 (+ High GI, reflections, shadows; GPU CSV stats) | ok, 146.7 s |
| `20261221_161906_634dc3` | Gameplay take (1080p, 60 s after a warm-up loop) | ok, 140.9 s |
| `20261221_162456_eff7dc` | Rebuild sequences (24 warm-up frames for 4K shots) | ok, 15.6 s |
| `20261221_162516_596357` | 4K shots S1–S4, S6, S7 at `CFG_FinalFast` | ok, 4,250.5 s |
| `20261221_163154_90e237` | Build editor | ok, 1.9 s ("Target is up to date": the Showcase package job had already compiled it) |
| `20261221_173607_18adff` | 4K stills (12) at `CFG_Still` (16 samples) | **killed by the queue's watchdog** after 2,013.6 s (exit 125): stills 01–08 were written, then the job was stopped during still 09, because Movie Render Queue writes nothing to its log while it renders and the job's `--idle` limit watched only the log (07). Stills 01–08 are kept |
| `20261221_173609_1336f3` | Automation tests re-run | ok, 19.1 s: 16 of 16 `Result={Success}`, `TEST COMPLETE. EXIT CODE: 0` (below) |
| `20261221_181004_e554e9` | Packaged smoke of the unchanged bench `Build\` (`-nullrhi`) | ok, 3.1 s (below) |
| `20261221_181133_3cf04d` | Rebuild sequences (adds the `Retake` stills group) | ok, 12.3 s |
| `20261221_181159_421903` | 4K stills `Retake` at `CFG_Still` (still 03 moved; 09–12 as planned) | ok, 1,033.3 s, 5 stills. Run with `--watch` on `Saved\MovieRenders`, so a new frame counts as progress |

**Four preview renders ran outside the queue, by mistake.** Early in the look work, `render_shots.py` was started directly instead of through the queue: `stills --config CFG_Preview --only Look` twice, `stills --config CFG_Preview --only Full` once and `shots --config CFG_Preview` once (all 1920×1080, 1 sample). The machine had no other Unreal job at the time; the last of them was registered with `ue_queue.py hold --pid 41892` while it ran. Every later render went through the queue. No bench run was running, so no measurement was affected.

### Render time (the film's budget: 75 minutes)

| Shot | Frames | Preset | Job time (start-up, 24 warm-up frames, frames) |
|---|---|---|---|
| S1 approach | 195 | `CFG_FinalFast` (2 samples) | 463 s |
| S2 enter high | 210 | `CFG_FinalFast` | 711 s |
| S3 duck track | 180 | `CFG_FinalFast` | 763 s |
| S4 bench | 180 | `CFG_FinalFast` | 690 s |
| S5 shelves | 150 | `CFG_FinalFast` (64 warm-up frames) | 609 s |
| S6 crane | 210 | `CFG_FinalFast` | 858 s |
| S7 pullback | 210 | `CFG_FinalFast` | 749 s |
| **Total** | **1,335** | | **4,860 s = 81.0 min** |

- **The budget was exceeded by 6 minutes (8 %).** The plan was made from S5's frame time (2.92 s per frame without start-up and warm-up); the other shots took 3.4–4.2 s per frame including both. The 4-sample timing test (339.7 s) is not counted.
- **Every shot uses 2 temporal samples.** The brief's guidance was about 8 for moves near the lens. At 6.9 s per frame for 4 samples, 8 samples on any shot would have broken the budget. S1, S4 and S5 were checked at 100 % crops and are clean. **S3 is not:** in its middle, ducks pass 1–2 m from the lens, and at 200 % the nearest duck's beak shows two copies, the doubled motion-blur edge of 2 samples. At normal size it reads as motion blur; it is left as it is and noted here.

### The 4K stills (`CFG_Still`: 3840×2160, 16 temporal samples, 96 warm-up frames per still)

Each still is a 2-frame camera cut; the first frame is kept (05 Part S). Time per still is from the end of the previous still (or the job's start) to its kept frame being written, read off the files' times; the first still of each job includes the editor's start-up.

| Still | Job | Time | Note |
|---|---|---|---|
| 01 hall wide | Full | 295 s | includes start-up |
| 02 west high | Full | 271 s | |
| 03 duck low | Retake | 284 s | includes start-up. Full's 03 (229 s) had a duck in front of the lens, blurred across a third of the frame: the camera stood inside a patrol circle. Moved to y −800, outside every circle |
| 04 test bench | Full | 237 s | |
| 05 rafters | Full | 236 s | |
| 06 window light | Full | 233 s | |
| 07 outside in | Full | 235 s | |
| 08 floor level | Full | 225 s | a duck passes close to the lens at the side, out of focus; kept as a foreground |
| 09 shelves | Retake | 249 s | |
| 10 clock window | Retake | 236 s | |
| 11 dartboard | Retake | 137 s | a moving duck in the lower right shows motion blur |
| 12 bench tools | Retake | 124 s | |

12 rendered stills (3840×2160) plus two 1920×1080 frames of the real-time capture (13, 14; not counted as 4K stills). Stills render time: 3,046.9 s (50.8 min) across both jobs; it is not part of the film's 75-minute budget. **Looked at:** every still at 1920 px (contact sheets of four), still 03 (both versions) at full size; every annotated still and the four upload-kit images after they were drawn. Two annotated stills were redrawn after that look: 01's title wrapped over the ducks and its body ran into a number, and 08's title wrapped over a shelf (both shortened); the corner mark got a soft dark halo, as it was faint on the bright wall of 04.

### The videos (ffprobe; checked by eye)

| File | Video | Length | Size | Audio |
|---|---|---|---|---|
| `TestTrust_Cinematic_4K.mp4` | H.264 High, 3840×2160, 30 fps, yuv420p, `+faststart` | 63.70 s | 142.1 MB | AAC 48 kHz: CC0 ambience (Thimras) + CC0 music bed (The Cynic Project) |
| `TestTrust_Gameplay_1080p60.mp4` | H.264 High, 1920×1080, 60 fps, yuv420p, `+faststart` | 58.00 s | 51.4 MB | AAC 48 kHz: the ambience only |
| `Fiverr\TestTrust_Fiverr.mp4` (from the cinematic, `fiverr_kit.py video --max-mb 48`) | H.264 High, 1920×1080, 30 fps | 63.70 s | 47.9 MB | as the cinematic |

- **No metadata:** `-map_metadata -1` and `-fflags +bitexact`. ffprobe shows only the container brand, the handler names and the codec tag `Lavc libx264`; no title, date, comment or tool name.
- **blackdetect and freezedetect** (`blackdetect=d=0.1:pix_th=0.10`, `freezedetect=n=0.001:d=0.5`): the cinematic has "black" and "frozen" spans only on its three cards (title 0–3.3 s, mutation card 21.1–25.5 s, end card 58.5–63.7 s: still images on a near-black background, as designed); nothing inside a shot or a live clip. The gameplay video: none.
- **Smoothness of the gameplay video:** 2 repeated frames of 3,359 (0.06 %), longest run 2 (08 §9).
- **Frames looked at:** each shot's first, middle and last 4K frame (contact sheets) and 100 % crops of S1, S3, S4 and S5; twelve frames of the finished cinematic (every card and caption); the gameplay video at 4, 12, 33 and 53 s; the stat-unit area at 6 and 16 s. The first look at the cinematic found the +0.25 ms caption's note running off the right edge; it was shortened and the film encoded again.

### Bench tests and the bench package after the media work

- **Automation tests** (job `20261221_173609_1336f3`, 18:09:45, after the director class and the CSV column were compiled into the editor): `TestTrust\Saved\Logs\Tests.log` has 16 `Result={Success}`, 0 failures, `TEST COMPLETE. EXIT CODE: 0`. The same 16 tests as S1.
- **Packaged smoke of the unchanged bench package** (job `20261221_181004_e554e9`, `Tools\smoke_packaged.bat`, `-nullrhi`): the bench `Build\Windows\TestTrust.exe` opened `/Engine/Maps/Templates/Template_Default`, initialised and quit cleanly; 0 `Error:` and 0 `Warning:` lines in its log.
- **The bench package was not rebuilt or touched by the media work.** Before the first Showcase job, a fingerprint of `Build\Windows\` was saved: a SHA-256 over every file's path, size and modification time (276 files), plus the SHA-256 of `TestTrust.exe` and the five pak/IoStore files. After all renders and captures, before the smoke, the whole fingerprint was identical. The smoke run itself writes into `Build\Windows\TestTrust\Saved\` (its log, `GameUserSettings.ini`, a crash-reporter ini: 277 files now), as every bench run does; the executable and the five pak files hash the same as before (checked again at the end of Stage B). The Showcase was packaged separately into the git-ignored `Build_Showcase\` (05 Part S).
