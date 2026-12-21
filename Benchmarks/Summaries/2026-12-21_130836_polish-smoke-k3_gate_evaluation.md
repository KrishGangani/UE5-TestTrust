# Gate evaluation 2026-12-21_130836_polish-smoke-k3

Counts are flagged / judged decisions (each the batch's runs of 3 consecutive rounds, judged as one). X0 = unchanged (any flag is a false positive).

## (a) baseline = the X0 runs interleaved in the same batch

| Rule | X0 (false positives) | S4E16 |
|---|---|---|
| TT | n/a | 0/1 (0%) |
| N1 | n/a | 1/1 (100%) |
| N2 | n/a | 1/1 (100%) |
| N3 | n/a | 0/1 (0%) |

## (b) baseline = the stored batch captured earlier

| Rule | X0 (false positives) | S4E16 |
|---|---|---|
| TT | 0/1 (0%) | 0/1 (0%) |
| N1 | 0/1 (0%) | 0/1 (0%) |
| N2 | 0/1 (0%) | 0/1 (0%) |
| N3 | 0/1 (0%) | 0/1 (0%) |


Stored baseline: `2026-11-21_050350_gate-stored_manifest.json` (10 valid runs). Evaluation batches: `2026-12-21_130836_polish-smoke_manifest.json`.
Rule parameters fixed before the data: Z = 3.0, floor = 0.1 ms, N1 ratio 1.05, N2 2.0 sd, N3 alpha 0.05; TT judges the median of 3 runs' medians (no p95).
