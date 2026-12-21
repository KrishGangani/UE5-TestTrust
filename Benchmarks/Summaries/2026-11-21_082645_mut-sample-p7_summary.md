# Mutation campaign `2026-11-21_082645_mut-sample-p7`

Target: UE5-TestTrust at `82f8901a2d49`, `TestTrust`; tests `StartsWith:TestTrust.Sample`. Raw data: `Benchmarks/Raw/2026-11-21_082645_mut-sample-p7_manifest.json`.

| Fate | Count |
|---|---|
| killed | 14 |
| timeout | 4 |
| crash | 0 |
| survived | 2 |
| stillborn | 2 |
| error | 0 |
| not run | 0 |

- **M1 mutation score** (stillborn and reviewed-equivalent excluded): **100.0%** (18 killed of 18)
- M1 before the equivalence review: 90.0%
- M1-naive (compile failures counted as kills): 90.9%
- Reviewed equivalent: 2

| Operator | Killed | Survived | Stillborn |
|---|---|---|---|
| ROR | 6 | 0 | 0 |
| AOR | 5 | 0 | 2 |
| COND | 3 | 0 | 0 |
| SDL | 4 | 0 | 0 |

Cost per mutant (build + test): median 9.8 s, max 132.9 s, over 22 mutants. Batches: 1: 2 mutants in ? s, 2: 3 mutants in 323.7 s, 3: 2 mutants in 255.4 s, 4: 15 mutants in 161.0 s.

## Survivors

| Id | Where | Operator | Change | Review |
|---|---|---|---|---|
| `8125da701a` | `Source/TestTrustSample/Private/TTSampleRules.cpp:8` | ROR | `<` → `<=` | equivalent: Damage < MinDamage vs Damage <= MinDamage differ only when Damage == MinDamage, and then both branches leave Damage at MinDamage. No input can tell them apart. |
| `1c78e5d36c` | `Source/TestTrustSample/Private/TTSampleRules.cpp:28` | ROR | `>` → `>=` | equivalent: Next > 0.f vs Next >= 0.f differ only when Next is exactly zero (or negative zero), and then both return a value equal to 0.f. No input can tell them apart. |
