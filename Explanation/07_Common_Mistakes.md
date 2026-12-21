# 07 · Common Mistakes: TestTrust

**Rule:** for every module, the mistakes that are easy to make here, **how to spot them, how to prevent them and how to debug them**. Mistakes **actually caught in this project** are marked ⚠ caught; they make the best interview stories. (Current to the mega-polish pass of 2026-12-21.)

---

## Mutation runner (Python, `Tools\`)

| Mistake | How to spot it | How to prevent it | How to debug it |
|---|---|---|---|
| ⚠ caught: **a pinned launch that hides the exit code.** `cmd /c start "" /wait /affinity <MASK> prog` returns 0 even when the program returns 3 or −1 | Every mutant "survives"; a deliberately failing test still gives exit 0 | `cmd /v:on /s /c "start "" /wait /affinity <MASK> prog & exit !errorlevel!"` (`tt_common.pinned`, `01b #14`) | Launch a program that exits 3 through the wrapper and print the return code (how it was found) |
| ⚠ caught: **a path with a space split by the queue.** The queue joins its arguments with spaces, so `D:/UNREAL PORTFOLIO/...` became two arguments | The job fails in 0.1 s: "can't open file 'D:\\UNREAL'" | Pass the whole command as one pre-quoted string (`tt_mutate.py queue` does) | Read the second line of the queue job log: it shows the exact command |
| ⚠ caught: **statement deletion inside a `for` header.** The first lexer treated `I < N;` in `for (…; I < N; ++I)` as a statement | The mutant list for UE5-UpdateBudget's scheduler contained `SDL 'Index < Clients.Num();'` | Statements must start at the bracket depth of their enclosing brace (`_statement_level`) | Run `tt_mutants.py <file>` on real code and read the SDL lines; the self-test now contains a `for` loop |
| ⚠ caught (self-review): **an exception between "apply" and "build" crashed the batch.** If `Mutant.apply()` refused (the file changed since planning), the code went on to classify a build result that was never assigned | A `NameError` traceback in the queue log; the batch stops; later mutants never run | Initialise the build result as "nothing ran" and catch `OSError`/`ValueError` around apply-build-test; the mutant becomes an *error* and is retried once | Edit a pristine file by hand and run a batch: the manifest's `detail` field names the problem |
| ⚠ caught (P4-R): **printing crashed a finished campaign.** The Windows console's cp1252 can't encode `→`, so `print()` raised after the batch had succeeded | `UnicodeEncodeError` in the driver; exit 1 although the queue job was ok | `sys.stdout.reconfigure(encoding="utf-8", errors="replace")`; write files as UTF-8 explicitly | Re-run `report`: it needs no Unreal |
| ⚠ caught (P4-R): **a running batch that already claims why it stopped** | The manifest said "all mutants have a fate" while mutants were still running | Leave the stop reason empty until the loop ends | Watch the manifest during a run (how it was found) |
| Mutating from the working tree | A campaign's results change when the target's author edits a file | Snapshot from a commit object only | The manifest records the full hash; re-plan at the same commit and compare ids |
| Snapshot inside the target repository | `git status` in the target shows new files | `check_destination()` refuses unless the path is outside or ignored | The SC2 self-test |
| The snapshot is a git checkout | Every first mutant of a file rebuilds a whole unity blob, then again on restore | Keep `.git` out of the snapshot's project folder and its parent (`01b #3`) | Compare `compile_actions` per mutant: more than 1–2 means a blob is being rebuilt |
| Faking timestamps after restoring a file | A "restored" build still behaves like the last mutant | Never touch timestamps; accept one recompile (`01b #1`) | Build after restore and check the file is compiled |
| Counting compile failures as kills | The score looks better than the suite is | Stillborn mutants are excluded; M1-naive is reported next to M1 to show the difference | Compare the two numbers in the report |
| Running mutants against a red suite | Every mutant is "killed" and the score is meaningless | The batch refuses unless the unmutated snapshot builds, exits 0 and runs ≥ 1 test with 0 failures | Batch exit code 3, "baseline not green" in the manifest |
| Trusting the exit code alone | A mutant crashes a test half-way, the controller still exits non-zero, but which tests ran is unknown | Also read `index.json` and compare the completed-test count to the baseline | `failed_tests` per mutant in the manifest |
| A substring filter that matches two suites | The baseline test count is higher than the suite's size | Always `StartsWith:` (`01b #5`) | `tests[]` in `index.json` |
| Mutating headers | Every mutant re-runs UHT and recompiles every includer; costs balloon (`01b #2`) | `.cpp` only | `uht_ran` and `compile_actions` in the probe |
| Reusing one editor process for several mutants | A test registered by a mutated DLL, or state left by the previous mutant, changes the next result | A fresh process per mutant (`04` §9) | — |
| A mutant that loops forever | The batch never ends | Test timeout max(120 s, 3 × baseline) and a tree kill | The *timeout* fate; the queue's own timeout is the second guard |
| ⚠ caught (mega-polish, by a new self-test): **a stop reason that said the opposite.** After a batch whose only mutant ended in *error* with one attempt left, the manifest said "remaining mutants are errors with no attempts left"; after the last attempt it said "all mutants have a fate". The test was `not pending()`, and `pending()` is empty exactly when the errors have no attempts left | A campaign with *error* fates whose last batch claims every mutant has a fate | `stop_reason()` names three states: errors left to retry, errors with no attempts left, all mutants have a fate. An *error* is never folded into "all have a fate" | `tt_mutate.py selftest` (`refusal_selftest`: a mutant planned on other text, three batches, each batch's reason checked) |
| Known weakness, not fixed: **`queue` gives up before the retry when every pending mutant errors.** The driver stops when a batch leaves as many mutants pending as it found. A batch in which all pending mutants end in *error* (first attempt) does exactly that | "a batch made no progress; stopping" although the mutants still have an attempt left | Run `queue` or `batch` once more: the second attempt then runs. A fix would count attempts instead of pending mutants; it was left out of the minimal pass because it can only be proved through real queue jobs | The manifest: `attempts: 1`, `fate: error`, and the `detail` text |
| ⚠ caught (mega-polish, by the real run): **predicting "killed" for a mutant that hangs.** `TestEqual` records a failure and the test goes on. Two `TicksToDrain` mutants (`>` → `<=` and the inverted `while`) failed the first check and then looped forever in the second (`05` B4) | A *timeout* fate where the plan said *killed*; 131 s instead of 10 s for that mutant | When predicting a fate, follow the mutant through **every** check of the test, not only to the first one that fails. In a real suite, return early after a failed check if later checks depend on it | The mutant's `_engine.log` has no `TEST COMPLETE` line, and its `_test.log` ends where the runner killed the process |
| A half-written manifest after a killed batch | JSON decode error on the next batch | Atomic write (`.tmp` then `os.replace`) | — |
| ⚠ caught (S7): **`git apply` inside another repository's ignored folder.** In a snapshot under `Tools\_work\`, `git apply` resolved the paths against this repository and changed nothing, with exit 0 | An "after" campaign whose score equals the "before" score | `GIT_CEILING_DIRECTORIES` = the snapshot's parent, and a check that every target changed (`tt_mutate.apply_patch`) | `tt_mutate.py selftest` (`patch_selftest`); hash a target before and after |
| ⚠ caught (code review, S7): **a patch whose line endings differ from the files.** `git diff` ran inside this repository, whose `* text=auto` turned the CRLF test file into an LF patch | `git apply` reports "patch does not apply" | Apply with `--ignore-whitespace`; keep the patch's bytes with `*.patch -text`, so its recorded SHA-256 stays valid | Count CRLF and LF in the patch and in the target |
| ⚠ caught (code review, S7): **an inherited `GIT_DIR`.** A git hook or wrapper that sets it redirects every git call of the runner to that repository | A snapshot or patch from the wrong repository | `main()` clears `GIT_DIR` and `GIT_WORK_TREE` | The self-test with `GIT_DIR` set |
| ⚠ caught (Phase 7): **comparing a CRLF file through a reader that normalises newlines.** `restore()` read the target with universal newlines and the pristine copy without, so they never matched | Every batch start rewrites (and so recompiles) the mutated files although nothing changed | Read both sides with `newline=""` | Compare the bytes: `open(path, newline="").read()` |
| ⚠ caught (Phase 7, while writing the crash self-test): the same normalisation in a test's own check | The test says "not restored" for a file that was restored | Read the bytes | — |

## Gate tools (Python: `run_bench.py`, `tt_gate.py`)

| Mistake | How to spot it | How to prevent it | How to debug it |
|---|---|---|---|
| ⚠ caught (code review, S3): **a pass on too few runs.** `criteria()` printed SC5 PASS for 0 false positives in 8 unchanged runs; the criterion needs ≥ 30 | A one-batch evaluation reports SC5 met | SC5 needs ≥ 30 judged `X0` runs as well as the rate | The report prints the count next to every rate |
| ⚠ caught (code review, S3): **rates with different denominators.** N1 and N3 skipped the runs before a batch's first `X0` (no reference yet), TT and N2 didn't, so "TT no worse than N1" compared different runs | Different totals in one column of the evaluation table | Every rule judges the same runs (`judge()`); before the first `X0`, N1 and N3 take the next `X0` | The selftest checks the totals |
| ⚠ caught (code review, S3): **an injected run in a baseline.** A mixed manifest passed as `--stored` would raise the baseline's median | A stored baseline with configs other than `X0` | `baseline_runs()` refuses it | — |
| ⚠ caught (code review, S3): **one crashed run stopping the batch.** A stub CSV made `csv_stats.analyse` raise | The batch ends early with a traceback | The run is kept as invalid (`capture unreadable`) | The manifest's `problems` list |
| ⚠ caught (code review, S3): **an unpinned batch.** With no P-core mask (the processor query failed), the old guard skipped pinning silently | Two levels of `GameThreadTime` about 1.6× apart | Refuse to run without a mask | The environment record's `cpu_affinity` |
| Two copies of the gate's command line | A batch measured under different arguments than the checks proved | One `GATE_ARGS` in `tt_common.py`, used by `run_checks.py` and `run_bench.py` (simplify pass, S3) | Diff the manifest's `common_args` against the check's `gate_args` |

## Probe plugin (`TestTrustProbe`)

| Mistake | How to spot it | How to prevent it | How to debug it |
|---|---|---|---|
| ⚠ caught (while writing the tests): **a test value that lands exactly on a boundary.** Alternating 10 ms / 20 ms frames put a running sum exactly on 0.1 s; whether `>=` holds then depends on float rounding | A test that passes or fails depending on the compiler's rounding | Choose test inputs with a clear margin (10 ms / 30 ms), and simulate expected frames before building | Print the running sums; look for values equal to the boundary |
| ⚠ caught (S1 check): **looking for the wrong column and the wrong event.** The scripts expected `TestTrustProbe/Injected` and both `BenchStart` and `BenchEnd` in the capture; the real column is `TestTrustProbe/GameThread/Injected`, and `BenchStart` sits on the frame before the first captured row (it starts the capture) | Every run would have been marked invalid by `run_bench.py`; the injected column summary was empty | Read the CSV header of a real capture before writing analysis code | `csv_stats.py` on one capture; print the header |
| ⚠ caught (code review): **PIE support plus `RequestExit`.** With PIE allowed, `-TTExit` would quit the whole editor, losing unsaved work; every PIE client would also open its own window | The editor closes about 25 s after pressing Play | Game worlds only | — |
| ⚠ caught (code review): **`FMath::Max(0.0, NaN)` is NaN.** `-TTWarmup=inf` or `nan` passed the clamp, the window never opened, and the run never ended | A gate batch that hangs until its timeout | `FMath::IsFinite` first, then clamp to a cap; fall back to the default | The `Options.Parse` test feeds `inf` and `nan` |
| ⚠ caught (code review): **injection after the window.** The spin kept running after `BenchEnd`, forever without `-TTExit` | Frame time stays high after the capture | Inject only while the window isn't done | — |
| ⚠ caught (code review): **a second window after a map change** | A second `BenchStart` in the log | One window per process | The `Probe already ran its window` log line |
| ⚠ caught (simplify pass): **a log line inside the last captured frame.** `CSV_EVENT` writes a log line (`CsvProfiler.cpp:4797–4799`), a variable cost in the measured `BenchEnd` frame | A max/p99 outlier on the last frame | `CSV_EVENT_NOLOG` there; log on the next frame | Compare the last frame's time with the rest |
| Comparing accumulated float deltas with plain `>=` | The window opens one frame early or late (299 or 301 instead of 300) | The half-frame rule in `FTTProbeWindow::Advance` | The `FixedStepFrames` test; `BenchStart on frame N` in the game log |
| Injecting with a loop count instead of wall time | The injected "1 ms" differs between machines and clock states | Spin on `FPlatformTime::Seconds()` | Compare `TestTrustProbe/GameThread/Injected` with the requested value |
| Quitting on the `BenchEnd` frame | A CSV without its trailing header and metadata rows (`finalised: false` in `csv_stats.py`) | Exit `ExitDelayFrames` frames later | `csv_stats.py` flags unfinalised captures |
| A probe that runs in every game | Normal play gets the injected cost or an unexpected exit | Off unless `-TTProbe` is on the command line | The `Options.Parse` test: no `-TTProbe`, not enabled |
| Accepting editor worlds in `DoesSupportWorldType` | Events and spins while someone edits a map | The probe: Game only; the workload: Game and PIE | — |

## Workload (`Source\TestTrust\`)

| Mistake | How to spot it | How to prevent it | How to debug it |
|---|---|---|---|
| ⚠ caught (code review): **a determinism hash over positions only.** The patrol position is a closed-form function of time, so it matches even when two runs sensed or decided differently | Two runs with different behaviour still report equal hashes | Hash rotation and the state-change count as well | Log the state-change count next to the hash |
| ⚠ caught (code review): **an end-of-run report inside the capture.** Logging the hash on the `BenchEnd` frame adds a variable cost to the last measured frame | A last-frame outlier | Report only once `IsCaptureDone()` is true, which is from the first frame after `BenchEnd` | Compare the frame the hash line names with the probe's `BenchEnd on frame` line |
| ⚠ caught (altitude review): **a frame counter kept by one tickable and read by another.** Two subsystems tick in no guaranteed order, so the reader sees the old or the new count | The report moves by one frame when the tick order changes | Compare `GFrameCounter` values (`06` §16) | Log `GFrameCounter` in both ticks |
| ⚠ caught (code review): **a workload subsystem in every game.** Without `ShouldCreateSubsystem`, every session would create (and tick) it | A tickable in `stat` views of a normal session | `ShouldCreateSubsystem` returns false without `-TTAgents` | — |
| `FMath::FRand` instead of a seeded `FRandomStream` | The start-position hash differs between runs | `FRandomStream(Seed)` for every random draw | Compare the `start-position hash` lines of two runs |
| Engine content missing from the packaged build | Agents invisible in the packaged game; a load warning in the log | `DirectoriesToAlwaysCook` for `/Engine/BasicShapes` | Search the packaged log for `Cube` |
| Spawning during the capture | Spawn cost in the measured frames | Spawn in `OnWorldBeginPlay`; the warm-up covers it | The spawn log line's time against `BenchStart` |

## Sample module (`TestTrustSample`)

| Mistake | How to spot it | How to prevent it | How to debug it |
|---|---|---|---|
| "Fixing" the deliberate gap before the smoke test | The boundary mutant is killed, and the smoke test no longer proves the runner can report a survivor | The gap is documented in the test file's header comment | `09` P4-R lists the expected survivor |
| `EditorContext` only on a test | The test is missing from `-game` runs | `EditorContext | ClientContext` | `Automation List` in each mode |
| Exact float comparison | A rounding difference fails the test | `TestEqual` with its float tolerance | The failure message prints both values |
| Putting rule constants in the `.cpp` and copying them into tests | A constant changes in one place only | One `static constexpr` in the header, used by both | — |
| Two test files defining the same helper in the same namespace | A unity build fails with a redefinition error, a non-unity build doesn't (so it can appear only on another machine or after adding a file) | One namespace per test file (`TTSampleTests`, `TTSampleEdgeTests`) | Build with `-DisableUnity` and without |

## Build and project files

| Mistake | How to spot it | How to prevent it |
|---|---|---|
| A module missing from `ExtraModuleNames` | Its tests are never found; the runner's baseline has 0 tests and refuses | List every project module in both targets |
| A public dependency that only a `.cpp` needs | Wider rebuilds for every mutant | Private unless a public header needs it |
| LF line endings in `.bat` files | `call :step` can fail to find its label | `.gitattributes` forces CRLF for `.bat`; files written on this machine are converted (Phase 4). ⚠ caught: an in-place `sed` edit silently turned a CRLF file back into LF; `file Tools\*.bat` is now part of the audit |
| No `DefaultInput.ini` with Enhanced Input enabled | `LogEnhancedInput: Warning: ... does not have a valid PlayerInput object` on every map load (grep the smoke log for `LogEnhancedInput`) | The two class lines from Epic's template (`05` A7) |
| Leaving the engine's `AndroidFileServer` plugin enabled | After the first editor run, `DefaultEngine.ini` has a new block with a random `SecurityToken` (`git diff` shows it) | `{ "Name": "AndroidFileServer", "Enabled": false }` in the `.uproject`; delete the block if it is already there |
| Copying a command-line switch that nothing reads (`-ExitAfterSeconds=0`) | The run "works", for another reason (`quit`) | Grep the engine source for a switch before relying on it |
| Expecting the Test configuration on the launcher engine | "Targets cannot be built in the Test configuration with this engine distribution" | Packaged Development for the gate; Development editor for mutants |
| ⚠ caught (portfolio brief rule 12): **`call :step ... \|\| exit /b` in a batch chain.** Run as `cmd /c script.bat`, the chain stops at a failed step but exits with 0, so the queue reports "ok" | A queue job marked ok whose log shows a step's `exit=` other than 0 | `if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%` after every step |
