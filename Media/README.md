# P03 · Media

Charts, the architecture picture and the Showcase screenshots. Every number in a chart or a caption comes from the bench batches ([README](../README.md) "Benchmark results", [09](../Explanation/09_Testing_And_Benchmarks.md)); the Showcase scene measures nothing.

## Charts and diagram

The two charts are drawn by [`Tools/make_charts.py`](../Tools/make_charts.py) from the committed benchmark manifests only (it reuses `tt_gate.evaluate`, so a chart can't disagree with the evaluation report; [05](../Explanation/05_Line_By_Line_Code_Explanation.md)). To redraw them: `python -I Tools\make_charts.py`.

| File | What it shows | Batches |
|---|---|---|
| `gate_rates.png` | Flag rates of the TestTrust gate and three naive gates, per injected cost (unchanged, +0.25, +0.5, +1.0 ms), against an interleaved and a stored baseline, with the 5 % false-positive line (09 S5) | `2026-11-21_053701_gate-eval1` … `060429_gate-eval4`, stored baseline `2026-11-21_050350_gate-stored` |
| `gate_runs.png` | Every evaluation run's median `GameThreadTime`, by batch and config (09 S4) | the same |
| `architecture.png` | The mutation runner's steps and the gate's parts: the overview of [02 §5–6](../Explanation/02_System_Architecture.md) as a picture | none (no measured value) |

## Showcase screenshots

Git holds 1920 px JPGs. The full-size PNGs (twelve stills at 3840×2160; two real-time frames at 1920×1080) are in the git-ignored `Portfolio/Screenshots/` and in the portfolio's shared drive folder. Made by [Tools/showcase/make_stills.py](../Tools/showcase/make_stills.py) ([05 S10](../Explanation/05_Line_By_Line_Code_Explanation.md)). The scene is **the Test Shed**, a timber workshop on an autumn morning; each rubber duck is one agent of the gate's benchmark workload (28 here, 1,000 on the bench).

**Raw** (no text added). Stills 01–12 are rendered with Movie Render Queue at 3840×2160, 16 temporal samples (2026-12-21; render times in 09, "Stage B"). 03 and 09–12 come from the `Retake` job. 13 and 14 are frames of the real-time capture of the packaged build and are not counted as 4K stills:

| File | Shot |
|---|---|
| [01_hall_wide_web.jpg](Screenshots/Raw/01_hall_wide_web.jpg) | The whole hall from the east end, 24 mm f/5.6: the rafters, the lamps, the ducks on patrol, the shelves and benches |
| [02_west_high_web.jpg](Screenshots/Raw/02_west_high_web.jpg) | From 3.8 m up at the west end, 20 mm f/5.6: the open door and the floor markings |
| [03_duck_low_web.jpg](Screenshots/Raw/03_duck_low_web.jpg) | At duck height, 40 mm f/4: ducks in focus, the shed out of focus behind |
| [04_test_bench_web.jpg](Screenshots/Raw/04_test_bench_web.jpg) | The test bench, 40 mm f/4: microscope, a circuit board, a meter and a lamp |
| [05_rafters_web.jpg](Screenshots/Raw/05_rafters_web.jpg) | From high in a corner, 18 mm f/8: the lamps, the windows and the whole floor |
| [06_window_light_web.jpg](Screenshots/Raw/06_window_light_web.jpg) | Morning light through the far windows onto the floor, ducks crossing it, 28 mm f/5.6 |
| [07_outside_in_web.jpg](Screenshots/Raw/07_outside_in_web.jpg) | From outside, through the open door, 35 mm f/5.6 |
| [08_floor_level_web.jpg](Screenshots/Raw/08_floor_level_web.jpg) | Low over the floor, 28 mm f/4; a passing duck at the side, out of focus |
| [09_shelves_web.jpg](Screenshots/Raw/09_shelves_web.jpg) | The shelves in the north-west corner, 32 mm f/4 |
| [10_clock_window_web.jpg](Screenshots/Raw/10_clock_window_web.jpg) | The clock over a window and the autumn trees outside, 24 mm f/5.6 |
| [11_dartboard_web.jpg](Screenshots/Raw/11_dartboard_web.jpg) | From the floor towards the dartboard wall, 28 mm f/4; a duck passes in the lower right |
| [12_bench_tools_web.jpg](Screenshots/Raw/12_bench_tools_web.jpg) | The tool bench close up, 40 mm f/4: a plane, a vice, a hammer, a tape measure |
| [13_debug_baseline_web.jpg](Screenshots/Raw/13_debug_baseline_web.jpg) | Real-time frame at 6.0 s of the take, no injected cost: `stat unit`, `stat unitgraph` and the director's status line. 1920×1080 |
| [14_debug_inject_1ms_web.jpg](Screenshots/Raw/14_debug_inject_1ms_web.jpg) | Real-time frame at 16.0 s of the same take, the probe injecting +1.0 ms: `Game` in `stat unit` is higher. 1920×1080 |

**Annotated** (Inter captions; values copied from the bench batches). 01–05 and 08 are drawn by `Tools/annotate.py` from [Tools/showcase/annotations.json](../Tools/showcase/annotations.json); 06, 07 and 09 by `make_stills.py`:

| File | Caption | Numbers |
|---|---|---|
| [01_hall_annotated_web.jpg](Screenshots/Annotated/01_hall_annotated_web.jpg) | All tests green. Would one catch a bug? | Mutation score of UE5-UpdateBudget's scheduler 92.1 % → 100 %; 3 survivor tests added |
| [02_mutation_annotated_web.jpg](Screenshots/Annotated/02_mutation_annotated_web.jpg) | Plant a bug. See whether a test fails. | 39 mutants; 13.9 s median per mutant over 106; 0 runner errors, 14 of 14 fates repeat |
| [03_workload_annotated_web.jpg](Screenshots/Annotated/03_workload_annotated_web.jpg) | The same frame, run after run. | 1,000 agents on the bench; 143 of 143 gate runs valid, one end-state hash in all 143 |
| [04_gate_annotated_web.jpg](Screenshots/Annotated/04_gate_annotated_web.jpg) | Slower, or just noise? | Caught 100 % at +1.0 ms, 88–94 % at +0.5 ms; about 12 s per decision |
| [05_honest_annotated_web.jpg](Screenshots/Annotated/05_honest_annotated_web.jpg) | Reliable at 1.0 ms. Not at 0.25 ms. | 41–56 % at +0.25 ms; false positives 3.1 % (stored) and 15.6 % (interleaved) against a 5 % target; gate v2 built, not measured |
| [06_debug_baseline_annotated_web.jpg](Screenshots/Annotated/06_debug_baseline_annotated_web.jpg) | The workload's own frame. (real-time frame 13) | None added. The numbers in the picture are the game's own on-screen timings: illustrative, not bench results |
| [07_debug_inject_annotated_web.jpg](Screenshots/Annotated/07_debug_inject_annotated_web.jpg) | Game time in stat unit rises. (real-time frame 14) | Bench gate: caught in 32 of 32 single runs at +1.0 ms. On-screen timings illustrative |
| [08_survivors_annotated_web.jpg](Screenshots/Annotated/08_survivors_annotated_web.jpg) | Three survivors, three real gaps. | none |
| [09_before_after_web.jpg](Screenshots/Annotated/09_before_after_web.jpg) | Before/after card: a no-cost frame beside a +1.0 ms frame of the same take, each with the first five lines of `stat unit` cut out below it at twice their size (1440×1080) | None added. On-screen timings are illustrative |

## Videos (not in git)

In the git-ignored `Portfolio/Video/` and the portfolio's shared drive folder. Made by [Tools/showcase/make_videos.py](../Tools/showcase/make_videos.py) ([05 S9](../Explanation/05_Line_By_Line_Code_Explanation.md)); how the real-time part was recorded and checked is in [08 §9](../Explanation/08_Debugging_And_Profiling.md). Both files: H.264 High, yuv420p, `+faststart`, no metadata.

| File | Format | Contents |
|---|---|---|
| `TestTrust_Cinematic_4K.mp4` | 3840×2160, 30 fps, 63.7 s (1,911 frames), AAC 48 kHz, 142.1 MB | Title card (Krish Gangani) → the shed from outside and from above with the ducks on patrol → a duck tracked at floor level → a card with the mutation score → the test bench → two real-time clips of the packaged build (+1.0 ms, then +0.25 ms; scaled from 1920×1080 and captioned as such) → shelves, a crane over the floor, a pull-back → end card with the bench numbers and the CC0 credits. 0.8 s cross-fades; CC0 ambience and a quiet CC0 music bed |
| `TestTrust_Gameplay_1080p60.mp4` | 1920×1080, 60 fps, 58.0 s (3,480 frames), AAC 48 kHz, 51.4 MB | One real-time take of the packaged Showcase build with `stat unitgraph` and `stat unit`, after a warm-up loop. The probe's injected game-thread cost steps 0 → +1.0 → 0 → +0.5 → 0 → +0.25 ms, about 10 s each (steps start at 8.7, 18.7, 28.6, 38.5 and 48.4 s); the label follows the step the game logged for each frame. Recorded with lower render settings for this run only (08 §9). Ambience only. On-screen timings are illustrative |

**The cinematic, part by part** (`CUT` in `make_videos.py`; 72.5 s of parts, 11 cross-fades of 0.8 s). Every shot is a Movie Render Queue render at 3840×2160 and 30 fps with 2 temporal samples (`CFG_FinalFast`; the budget did not allow more, 09 "Stage B"):

| Part | Seconds used | Source |
|---|---|---|
| Title card | 4.0 | Inter, drawn by `make_videos.py cards` |
| S1 approach | 6.5 | 35 mm f/5.6 |
| S2 enter high | 7.0 | 20 mm f/5.6, captioned (the workload) |
| S3 duck track | 6.0 | 35 mm f/5.6; at 200 % the nearest duck's beak shows a doubled motion-blur edge (2 samples) |
| Mutation card | 6.0 | "Do the tests notice a planted bug?": the 39 mutants as squares, before (35 of 38 caught, 92.1 %) and after the three survivor tests (38 of 38), drawn by `make_videos.py cards` from the bench numbers |
| S4 bench | 6.0 | 35 mm f/4, captioned (the survivors) |
| Real time, +1.0 ms | 6.0 | `gameplay_60.mkv`, from 2.5 s before the +1.0 ms step, scaled to 2160, captioned |
| Real time, +0.25 ms | 6.0 | `gameplay_60.mkv`, from 2.5 s before the +0.25 ms step, scaled to 2160, captioned |
| S5 shelves | 5.0 | 32 mm f/4 (64 warm-up frames) |
| S6 crane | 7.0 | 24 mm f/5.6, captioned (the honest result) |
| S7 pull-back | 7.0 | 20 mm f/5.6 |
| End card | 6.0 | Bench numbers, CC0 credits, Krish Gangani |

**Smoothness of the gameplay recording** (measured by `make_videos.py gameplay` with [Tools/showcase/measure_repeats.py](../Tools/showcase/measure_repeats.py), 2026-12-21; a frame is a repeat when it differs from the one before by less than 0.1 at 480×270 greyscale; the first and last second, the fades, are left out): **2 repeated frames of 3,359 (0.06 %), longest run 2.** Both are one 48 ms game frame during the +1.0 ms step, held for its real length (08 §9). The limit is under 2 % and no run of 3 or more.

## Upload kit (not in git)

In `Portfolio/Fiverr/` and the shared drive folder. Built and checked by [Tools/fiverr_kit.py](../Tools/fiverr_kit.py) from [Tools/showcase/fiverr_kit.json](../Tools/showcase/fiverr_kit.json) ([05 S11](../Explanation/05_Line_By_Line_Code_Explanation.md)). `fiverr_kit.py check` prints `KIT OK`.

| File | What it is |
|---|---|
| `01_cover_1024x768.png` | The cover: a 4:3 part of still 01, darkened towards the bottom for the text, with the project name, one line and three bench numbers (92.1 % → 100 % mutation score with 3 new tests; 13.9 s median per mutant; 100 % caught at +1.0 ms) |
| `02_mutation_1024x768.png` | Still 04, the test bench, captioned "Mutation testing: plant one bug at a time, see whether a test fails" |
| `03_before_after_1024x768.png` | The before/after card (annotated 09) |
| `04_shed_1024x768.png` | Still 07: the shed from outside, captioned with the art's source (Poly Haven, CC0) |
| `TestTrust_Fiverr.mp4` | The cinematic at 1920×1080, 30 fps, 63.7 s, H.264, 47.9 MB |
| `TestTrust_Project_Explained.pdf` | 7 pages in plain English: problem, investigation, solution and architecture, tests, measured results with their limits, the Showcase. Built from `Project_Explained.md` in the same folder |
| `Fiverr_Portfolio.txt` | Listing title (42 characters) and description (1,176 characters) |
