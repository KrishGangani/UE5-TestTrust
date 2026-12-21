# 12 · Future Scalability: TestTrust

How the two tools would grow into a studio pipeline. Nothing here has been built or measured.

| Direction | What changes | Why it is plausible from this project's data |
|---|---|---|
| Nightly campaigns on changed files only | Plan mutants only for `.cpp` files touched since the last campaign; reuse reviews by mutant id | Ids are stable per commit snapshot (`05` D3); a mutant costs about 14 s, so 200 changed-file mutants fit in about 45 min |
| Parallel batches on a build farm | One snapshot per agent, each running a disjoint slice of the pending list | Batches are already independent and resumable, with atomic manifests (`09` Phase 7, crash self-test) |
| Per-mutant test selection | Run only the tests that execute the mutated function | The editor launch, not the tests, dominates today, so the gain comes only once suites are long |
| Header and template mutants | Mutate headers with UHT-aware rebuild accounting, or move to mutant schemata with a Clang front end | Header mutants cost about 4 compiles each (`09` P2); out of scope in v1 |
| A gate that meets 0.25 ms | Several candidate runs per decision, longer captures, or a quieter machine | Within-batch spread of 0.2–0.7 ms is the limit (`09` S5). Gate v2 (k = 3, median only, two priming runs) is implemented and its parameters are fixed (`02` §7), but its batches were not run, so whether it helps is still unknown (`11` §2) |
| CI integration | `tt_gate.py decide` as a pre-merge step; results exported to Gauntlet/Horde telemetry instead of local files | One decision takes about 12 s plus build time (SC8) |
| The Showcase as a second gate workload | Run `tt_gate.py` on the Showcase map's packaged build: the same agents with real render cost (Lumen, shadows), a fixed camera path, CSV windows from the probe | The director already runs the gate's own agent class and the probe's own injected cost (05 Part N). It is media only today: a 60 fps cap, a screen recorder and no CPU pinning, so none of its timings is a result. A gate on it would need its own baseline and its own false-positive measurement |

**Done in Stage B (media, 2026-12-21):** the recorded demonstration that was dropped in v1: the Showcase map, 4K stills, the cinematic and the real-time recording (05 Part N and Part S, 08 "Showcase media", `Media\README.md`).
