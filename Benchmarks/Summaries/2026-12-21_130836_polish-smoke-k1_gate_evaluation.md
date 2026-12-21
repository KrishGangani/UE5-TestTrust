# Gate evaluation 2026-12-21_130836_polish-smoke-k1

Counts are flagged / judged runs. X0 = unchanged (any flag is a false positive).

## (a) baseline = the X0 runs interleaved in the same batch

| Rule | X0 (false positives) | S4E16 |
|---|---|---|
| TT | 1/4 (25%) | 4/4 (100%) |
| TT-median | 0/4 (0%) | 0/4 (0%) |
| N1 | 0/4 (0%) | 3/4 (75%) |
| N2 | 0/4 (0%) | 3/4 (75%) |
| N3 | 2/4 (50%) | 4/4 (100%) |

## (b) baseline = the stored batch captured earlier

| Rule | X0 (false positives) | S4E16 |
|---|---|---|
| TT | 0/4 (0%) | 4/4 (100%) |
| TT-median | 0/4 (0%) | 0/4 (0%) |
| N1 | 0/4 (0%) | 0/4 (0%) |
| N2 | 0/4 (0%) | 1/4 (25%) |
| N3 | 0/4 (0%) | 1/4 (25%) |


Stored baseline: `2026-11-21_050350_gate-stored_manifest.json` (10 valid runs). Evaluation batches: `2026-12-21_130836_polish-smoke_manifest.json`.
Rule parameters fixed before the data: Z = 3.0, floor = 0.1 ms, N1 ratio 1.05, N2 2.0 sd, N3 alpha 0.05; TT judges the median and the p95 of one run.
`TT-median` is the v1 rule without its p95 half. It is not a pre-registered gate: it shows, on the same runs, what dropping the p95 changes.
