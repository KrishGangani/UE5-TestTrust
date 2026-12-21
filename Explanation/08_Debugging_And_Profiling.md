# 08 · Debugging And Profiling: TestTrust

**Rule:** how to see each part working and how to find out why it didn't, with the exact commands for UE 5.8.4 on this machine. Every command that starts Unreal (a build, the editor, the game) goes **through the machine queue** (`tools\ue_queue.py run --project P03 …`); a direct start would disturb other projects' benchmarks. Engine references are relative to `Engine/Source/`.

---

## 1. Where everything is written

| What | Where | Committed? |
|---|---|---|
| A queue job's console output and exit status | `D:\UNREAL PORTFOLIO\tools\ue_queue\jobs\<job id>.log`, and one line per job in `tools\ue_queue\history.jsonl` | no (outside the project) |
| A mutation campaign's manifest (config, environment, every mutant's fate, cost, failed tests; every batch's baseline and stop reason) | `Benchmarks\Raw\<campaign>_manifest.json` | **yes** |
| One mutant's logs | `Benchmarks\Raw\<campaign>\<id>_a<attempt>_build.log` (console), `_ubt.txt` / `_ubt.json` (UBT's own logs), `_test.log` (the pinned launcher), `_engine.log` (the editor's full log) | no (ignored: they contain local paths) |
| One mutant's test report | `Tools\_work\<campaign>\<project>\Saved\TestTrustReports\<id>_a<attempt>\index.json` | no (inside the snapshot) |
| The campaign report | `Benchmarks\Summaries\<campaign>_summary.md` (`tt_mutate.py report`) | **yes** |
| A gate run's capture and log | `Benchmarks\Raw\<batch>_<Config>_r<round>.csv` and `.log` | no |
| A gate batch's manifest and summary | `Benchmarks\Raw\<batch>_manifest.json`, `Benchmarks\Summaries\<batch>_summary.md` | **yes** |
| A gate evaluation | `Benchmarks\Summaries\<label>_gate_evaluation.md` (`tt_gate.py evaluate`) | **yes** |
| A step check (`run_checks.py`) | `Benchmarks\Raw\<batch>_<step>check_manifest.json` plus one log per step and the packaged runs' CSVs and game logs | the manifest |

Every log the tools write starts with the exact command line as its first line (`# …`), so any step can be repeated as it ran.

## 2. A mutant: why did it get this fate?

Read the fate in the manifest (`mutants[].fate`, `detail`, `failed_tests`, `build_s`, `test_s`, `compile_actions`), then the logs in this order:

| Fate | Where the evidence is | What it looks like |
|---|---|---|
| **stillborn** | `_build.log` | `error C2678`-style lines (`COMPILE_ERROR` in `tt_mutate.py`); the build exited non-zero |
| **error** | `_build.log` without a compile error, or `detail` | A hung build (killed at 1,200 s), a locked file, or a mutant that couldn't be applied (`detail` holds Python's message). Retried once |
| **timeout** | `_test.log` and `_engine.log` | The engine log stops in the middle of a test: an endless loop. The runner killed the tree after max(120 s, 3 × the baseline's test time) |
| **crash** | `_engine.log` | No `TEST COMPLETE` line, no `index.json`; usually `Assertion failed: (Index >= 0) & (Index < ArrayNum)` (`Runtime/Core/Public/Containers/Array.h:1339`, 9 of S6's 11 crashes) or `EXCEPTION_ACCESS_VIOLATION` with a call stack into the mutated function |
| **killed** | `index.json` and `_engine.log` | `failed > 0` and the names in `failed_tests`; the engine log has `TEST COMPLETE. EXIT CODE: -1` and the failing assertion (`Expected 'X' to be Y, but it was Z`) |
| **survived** | `_engine.log` | `TEST COMPLETE. EXIT CODE: 0`, every test `Result={Success}`. Read the mutated line next to the tests: which input would tell the two versions apart? That input is the missing test (S6 → S7) |

**How many files did a mutant recompile?** `compile_actions` in the manifest, or `[n/m] Compile …` lines in `_build.log`. It should be exactly 1 for a `.cpp` mutant; more means the file was in a unity blob or a header changed (`01b #2–3`).

**Where a mutant's seconds go** (S6–S8 medians, `09`): build about 4 s, of which about 1.3 s is UBT's fixed overhead (no-op build, `09` P2) and the rest one compile and one DLL link; test launch about 10 s, almost all of it editor start-up (the tests themselves take under 1 s). The rare 30–60 s launch is the editor starting the shared Zen storage server (`Launching executable … zenserver` and `Waiting for ZenServer to be ready` in `_engine.log`).

## 3. Reproducing one mutant by hand

The runner never needs this. It is for checking a surprising fate.

1. Find the mutant in the manifest: `file`, `start`, `end`, `original`, `replacement`.
2. List the snapshot's mutants with the same ids: `cd Tools\_work\<campaign>\<project>` then `python -I ..\..\..\tt_mutants.py <file>` (the relative path as in the manifest; `05` D3 explains why ids match only on the snapshot's bytes).
3. Apply it to the snapshot file, from Python: `tt_mutants.Mutant(file, op, start, end, original, replacement, line, col).apply(text)` on the text of `_pristine\<file>`, written back with `newline=""`.
4. Build and test **through the queue** with the two command lines at the top of `<id>_a1_build.log` and `<id>_a1_test.log`.
5. Restore: copy `Tools\_work\<campaign>\_pristine\<file>` back, or simply start the next `tt_mutate.py batch`, which restores every target file first.

## 4. The test suite on its own

| Want | Command (through the queue) |
|---|---|
| Run the project's tests | `Tools\run_tests.bat` (filter `StartsWith:TestTrust`); report in `TestTrust\Saved\Automation\Reports\index.json`, log in `TestTrust\Saved\Logs\Tests.log` |
| One suite | `Tools\run_tests.bat StartsWith:TestTrust.Probe` |
| See which tests exist, without running them | `UnrealEditor-Cmd.exe <uproject> -ExecCmds="Automation List;Quit" -unattended -nullrhi -log` (`Automation List` is handled at `Developer/AutomationController/Private/AutomationCommandline.cpp:602`) |
| Why is the suite empty? | The module isn't in the `.uproject` or isn't loaded in that context, or the test lacks `EditorContext` and the run is in the editor (`06` §3) |

A plain filter is a **substring** match; `StartsWith:` selects one suite (`01b #5`).

## 5. A gate run: is it valid, and what did it measure?

`run_bench.py` records every reason a run can't be judged in `runs[].problems`; an invalid run is kept and never judged.

| Problem | Meaning | Look at |
|---|---|---|
| `exit code N` / `timed out` | The game crashed, or never quit (it quits 3 frames after `BenchEnd` only with `-TTExit`) | the run's `.log`: the last lines; `BenchEnd on frame` present? |
| `capture unreadable` / `no capture` | No CSV, or a stub of one row | Was `-csvStartOnEvent=BenchStart` reached? The log must show `BenchStart on frame 300` (5 s × 60) |
| `capture not finalised` | The CSV lacks its trailing header and metadata rows: the profiler didn't finish its file | the exit came too early |
| `N frames instead of 1200` | The window opened or closed on the wrong frame | `BenchStart on frame …` and `BenchEnd on frame … after … captured frames` in the log |
| `BenchEnd missing from the capture` | The stop event wasn't recorded inside the capture | `EVENTS` column of the last row |
| `N log errors` | An `Error:` line, for example a failed agent spawn | `grep "Error:" <run>.log` |

**What a valid capture contains:** 1,200 rows; the columns `FrameTime`, `GameThreadTime`, `RenderThreadTime`, `GPUTime` and `TestTrustProbe/GameThread/Injected` (only on frames that injected); the events `TestTrustProbe/BenchEnd` on the last row and usually two `PSO/…` events; the metadata keys `ttruntag`, `ttwarmup`, `ttcapture`, `ttinjectms`, `ttinjectevery`, `ttagents`, `ttseed`, `ttwork` (lower-cased by the file). `BenchStart` is never in the capture it starts (`09` S1).

**Analyse one capture by hand:** `python -I Tools\csv_stats.py <run>.csv` (all default columns), `--columns GameThreadTime`, `--skip 60` (drop the first second), `--split-event BenchEnd` (statistics before, on and after an event's frame), `--json out.json`.

**Is the workload the same in two runs?** Compare the two hash lines in each run's log: `Spawned 1000 agents (seed 1, work 128) in … ms; start-position hash 0x7F189215` and `End-state hash 0x… (N state changes) at world time … s`. Equal hashes mean the same frames were simulated; a different end-state hash with an equal start hash means the simulation diverged during the run (`09` S2).

**Why was a run flagged?** `python -I Tools\tt_gate.py decide --baseline <stored manifest> --candidate <batch manifest> --run <run name>` prints the run's median and p95 `GameThreadTime` against the two limits; exit 3 means "regression".

## 6. Profiling the workload

These are for looking, not measuring: the gate's numbers come only from pinned `run_bench.py` batches.

| Want | How (packaged build, through the queue) |
|---|---|
| Live frame, game, render and GPU times on screen | Add `-ExecCmds="stat unit"` to a windowed run (`stat unit` is the engine's `Unit` stat, `Runtime/Engine/Private/UnrealEngine.cpp:19705`) |
| A timeline of every frame | Add `-trace=default -tracefile=D:\…\run.utrace` (`Runtime/Core/Private/ProfilingDebugging/TraceAuxiliary.cpp:1952, 1987`); open the file with `Engine\Binaries\Win64\UnrealInsights.exe`. The gate's own runs pass `-traceautostart=0` (`:2378`), so they never trace |
| Where the game thread's 5–6 ms go | In Insights' Timing view: the agents' `TickComponent` under `TG_PrePhysics`, then the probe's `Tick` under the tickables after `TG_PostPhysics`; with an injection, the `TestTrustProbe/Injected` scope inside the probe's tick |
| Is the frame game-thread bound? | `FrameTime` ≈ `GameThreadTime` in the capture (S2: within 0.03 ms) while `RenderThreadTime` (about 3.4 ms) and `GPUTime` (about 3 ms) stay lower |

## 7. The probe's own lines (what a healthy run prints)

```text
LogTTProbe: Display: Probe active: warm-up 5.000 s, capture 20.000 s, inject 0.250 ms every 1 frame(s), tag '<run>'
LogTTWorkload: Display: Spawned 1000 agents (seed 1, work 128) in 36.1 ms; start-position hash 0x7F189215
LogTTProbe: Display: BenchStart on frame 300 (world time 5.000 s)
LogTTWorkload: Display: End-state hash 0x2C812651 (612 state changes) at world time 25.016668 s
LogTTProbe: Display: BenchEnd on frame 1500 after 1200 captured frames
```

The end-state line and the `BenchEnd` line come from the first frame after the capture (frame 1,501); their order depends on which subsystem ticked first, and doesn't matter (`05` E2). A second world in the same process prints `Probe already ran its window …` and does nothing.

## 8. The runner itself

| Symptom | Likely cause | Check |
|---|---|---|
| `batch` exits 3 before any mutant | The unmutated snapshot doesn't build, or its suite isn't green (the runner refuses on purpose) | the batch's `b<NN>_baseline_build.log` / `_engine.log` |
| A queue job "ok" but nothing happened | The command never reached the script (an unquoted path with a space) | the second line of the job log |
| Every mutant survives | Test exit codes lost, or the wrong filter | `tt_mutate.py selftest`; the filter in the config (`StartsWith:`) |
| An "after" campaign scores the same as "before" | The patch didn't apply | `target.patches` in the manifest must list the patch's SHA-256 and its target files; `tt_mutate.py selftest` checks the patch path |
| The batch stops early | The time budget: `batches[].stopped` says why | `estimate_seconds()` stops before the budget would be exceeded |
| A file still mutated after a killed batch | Expected: the next `batch` restores every target file from `_pristine\` first | compare the file with `_pristine\` |

Self-tests that need no Unreal: `python -I Tools\tt_mutants.py --selftest`, `python -I Tools\tt_mutate.py selftest`, `python -I Tools\csv_stats.py --selftest`, `python -I Tools\tt_gate.py selftest`.

---

## 9. Showcase media: how the real-time capture was checked (Stage B, 2026-12-21; media only)

Nothing in this section is a result of the project. These are checks that the **recording** is honest and smooth. The numbers on screen in the gameplay video are that run's own and are labelled illustrative; every number in a caption or on a card is from 09.

**Why a real-time capture at all.** Movie Render Queue frames contain no `stat` display and no on-screen messages (06 §25), and the injected cost is a game-thread cost that only shows as time. So the "Game" line and the director's status line exist only in a recording of the packaged Showcase build (`Build_Showcase\`, packaged by `package_showcase.bat`; the bench package `Build\` is not used and not changed).

**Probe 1, the Showcase as built** (`capture_gameplay.py --probe`, queue job `20261221_160258_84db1c`, 7,800 CSV frames, 1920×1080, `t.MaxFPS 60`):

| Injected | Frames | Frame time median / p99 | Game thread median | Render thread median | GPU median |
|---|---|---|---|---|---|
| 0 ms | 3,291 | 42.81 / 58.17 ms | 2.86 ms | 42.78 ms | 23.68 ms |
| +1.0 ms | 1,100 | 42.91 / 52.22 ms | 2.68 ms | 42.87 ms | 23.11 ms |

- **About 23 fps, render-thread bound.** Every frame was over 25 ms. The CSV's largest render-thread entry was `Exclusive/RenderThread/RenderShadows`, 20.8 ms median, with 987 shadow-depth draw calls per frame: the project keeps the engine default `r.Shadow.Virtual.Enable=0` (`VirtualShadowMapArray.cpp:160-162`), so the twelve shadow-casting local lights (four lamps, eight panel lights) render classic shadow maps of the hall every frame.
- **The per-step split of this probe is wrong.** It guessed each frame's step by summing frame times from the CSV's first row; the CSV starts with the loading frames, so the guess was seconds off, and the game-thread medians did not rise with the injected cost. Fixed by the director's CSV column `TTShowcaseInjectedMs` (05 N1, 07). Probes 2 and 3 use it.

**Probe 2, virtual shadow maps for this process** (`--cvars r.Shadow.Virtual.Enable=1`, job `20261221_161309_b3880c`): frame time median 17.05 ms, p99 31.44 ms at 0 ms injected; 553 of 2,239 frames over 25 ms. Render thread 10.81 ms median; now GPU-bound (16.77 ms median).

**Probe 3, also the High scalability groups for GI, reflections and shadows** (`--cvars r.Shadow.Virtual.Enable=1,sg.GlobalIlluminationQuality=2,sg.ReflectionQuality=2,sg.ShadowQuality=2,r.GPUCsvStatsEnabled=1`, job `20261221_161624_f97785`):

| Injected | Frames | Frame time median / p99 / max | Game thread median | GPU median / p99 | Frames over 25 ms |
|---|---|---|---|---|---|
| 0 ms | 2,071 | 16.67 / 18.02 / 23.31 ms | 1.74 ms | 13.60 / 18.58 ms | 0 |
| +0.25 ms | 600 | 16.66 / 17.05 / 19.54 ms | 1.95 ms | 12.83 / 18.08 ms | 0 |
| +0.5 ms | 600 | 16.66 / 17.28 / 18.74 ms | 2.21 ms | 14.04 / 18.58 ms | 0 |
| +1.0 ms | 600 | 16.67 / 18.93 / 21.67 ms | 2.79 ms | 14.21 / 19.37 ms | 0 |

- With the frames sorted by the director's own column, the game-thread median rises with the injected cost (+0.21, +0.47, +1.05 ms over the 0 ms step). That is the mechanism the video shows; it is not a gate result (the gate's rates are in 09 S5).
- The largest GPU pass was `GPU/Lights` (5.79 ms median). 65 of the last 3,700 frames took over 17.5 ms and 4 over 20 ms; none over 33.4 ms. Good enough for a 60 fps take: a frame that misses the 16.7 ms slot is shown once, a little late, not repeated.
- **These four settings are the take's only render changes**, set with `-dpcvars=` for that process (`DeviceProfileManager.cpp:737-768`; 06 §26). The 4K cinematic frames use the project's own settings, so the gameplay video's shadows and GI differ slightly from the film's.

**The take** (`capture_gameplay.py --cvars r.Shadow.Virtual.Enable=1,sg.GlobalIlluminationQuality=2,sg.ReflectionQuality=2,sg.ShadowQuality=2`, job `20261221_161906_634dc3`). The game ran one full loop of steps (66 s of world time) as warm-up; recording started at the second start of step 0. 60 s of the window were recorded with Windows Graphics Capture at the display's 165 Hz (`gameplay_raw.mkv`, every presented frame once with its time stamp). The CSV profiler was off in the take: a running capture draws its own frame counter on screen.

**Verified on the files** (`make_videos.py retime` → `gameplay_60.json`; `gameplay` → `gameplay_repeats.json`):
- Raw capture: 3,557 frames in 59.98 s. The first 1.2 s are dropped (`TRIM`): Windows Graphics Capture started with a 291 ms stall at 0.04 s.
- 3,478 game frames written at 60 fps for 58.0 s of video (58.38 s of real time); 56 to 62 game frames per real second.
- Gaps between presented frames: mean 16.78 ms, p99 31.0 ms, max 37.0 ms (up to six 165 Hz refreshes), except **one frame of 48 ms** at 17.08 s of the video (inside the +1.0 ms step), which is held for its real length (3 output frames).
- Finished file `TestTrust_Gameplay_1080p60.mp4`: **2 repeated frames of 3,359 checked (0.06 %), longest run 2.** The smoothness rule (under 2 %, no run of 3) holds; the two repeats are the held 48 ms frame.
- Step labels come from the game's own log lines; on frames of each step the label matches the status line's "injected game-thread cost" (checked at 4, 12, 33 and 53 s).

**How to repeat it.** Package the Showcase (`package_showcase.bat`, through the queue), then `capture_gameplay.py --probe --cvars …` through the queue and read the per-step lines; then the same without `--probe`; then `make_videos.py retime` and `gameplay`. If the probe shows frames over 25 ms in any step, lower render cost further with `--cvars` (per process only) before recording.
