"""P03 TestTrust - the perf gate: is a run slower than its baseline, and how often is that verdict wrong?

Rules (01 section 6.2; parameters fixed before any gate data, 02 section 7):
  TT  (ours) flag if the run's median OR p95 GameThreadTime exceeds the baseline runs' median + max(FLOOR, Z * 1.4826 * MAD)
  N1  flag if the run's mean FrameTime > 1.05 x the mean FrameTime of ONE reference run ("+5% vs last run")
  N2  flag if the run's mean GameThreadTime > mean + 2 sd of the baseline runs' means (a classic 2-sigma alert)
  N3  flag if a frame-level one-sided Mann-Whitney test (the run's frames vs ONE reference run's frames) gives
      p < 0.05 and the run's median is higher (treats frames as independent samples: hypothesis H5)
The run is the sampling unit everywhere except N3, which exists to measure what goes wrong when it isn't.

Gate v2 (parameters fixed before any v2 data, 02 section 7): one decision judges K_V2 = 3 runs of the candidate as one.
  TT  flag if the median of the three runs' median GameThreadTime exceeds the same robust limit (median only, no p95)
  N1, N2, N3 get the same three runs: the mean of their means (N1, N2) and their pooled frames (N3)

Commands
  decide   --baseline MANIFEST --candidate MANIFEST --run NAME [NAME NAME]
                                                                     TT verdict for one run (v1) or three runs (v2)
  evaluate --stored MANIFEST --batches M [M ...] [--label L] [--k 3]
                                                                     false-positive and detection rates of every rule,
                                                                     (a) against the X0 runs interleaved in the same
                                                                     batch and (b) against the stored baseline;
                                                                     --k 3 judges v2 decisions instead of single runs
  selftest                                                           checks the statistics on synthetic runs
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS_DIR)
import csv_stats  # noqa: E402  (same folder)

PROJECT_DIR = os.path.dirname(TOOLS_DIR)
RAW_DIR = os.path.join(PROJECT_DIR, "Benchmarks", "Raw")
SUMMARY_DIR = os.path.join(PROJECT_DIR, "Benchmarks", "Summaries")

Z = 3.0             # robust "three-sigma" control limit
FLOOR_MS = 0.10     # smallest change worth flagging: 0.6% of a 60 fps frame, below the smallest injected size
MAD_TO_SIGMA = 1.4826
N1_RATIO = 1.05
N2_SIGMAS = 2.0
N3_ALPHA = 0.05
MIN_BASELINE = 3                     # fewer runs give no usable median and MAD
K_V2 = 3                             # gate v2: runs per decision
V1_STATS = ("median", "p95")         # gate v1 flags on either statistic of one run
V2_STATS = ("median",)               # gate v2 flags on the median only (every interleaved v1 false positive was a p95)
INJECTED = ("X025", "X05", "X10")
CONDITIONS = (("a", "interleaved"), ("b", "stored"))
GT = "GameThreadTime"
FT = "FrameTime"


# ------------------------------------------------------------------------------------------------------------- rules

def robust_limit(values: list[float]) -> float:
    centre = statistics.median(values)
    mad = statistics.median([abs(v - centre) for v in values])
    return centre + max(FLOOR_MS, Z * MAD_TO_SIGMA * mad)


def rule_tt(baseline: list[dict], run: dict, stats: tuple[str, ...] = V1_STATS) -> tuple[bool, dict]:
    detail = {}
    for stat in stats:
        limit = robust_limit([b["stats"][GT][stat] for b in baseline])
        detail[stat] = {"value": run["stats"][GT][stat], "limit": limit}
    return any(d["value"] > d["limit"] for d in detail.values()), detail


def rule_n1(reference: dict, run: dict) -> bool:
    return run["stats"][FT]["mean"] > N1_RATIO * reference["stats"][FT]["mean"]


def rule_n2(baseline: list[dict], run: dict) -> bool:
    means = [b["stats"][GT]["mean"] for b in baseline]
    return run["stats"][GT]["mean"] > statistics.mean(means) + N2_SIGMAS * statistics.stdev(means)


def mann_whitney_greater(sample: list[float], reference: list[float]) -> float:
    """One-sided p-value that `sample` tends to be larger than `reference` (normal approximation, tie-corrected)."""
    n1, n2 = len(sample), len(reference)
    combined = sorted([(v, 0) for v in sample] + [(v, 1) for v in reference])
    ranks, ties, i = [0.0] * len(combined), 0.0, 0
    while i < len(combined):
        j = i
        while j + 1 < len(combined) and combined[j + 1][0] == combined[i][0]:
            j += 1
        average = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = average
        t = j - i + 1
        ties += t ** 3 - t
        i = j + 1
    r1 = sum(rank for rank, (_, group) in zip(ranks, combined) if group == 0)
    u = r1 - n1 * (n1 + 1) / 2.0
    n = n1 + n2
    variance = n1 * n2 / 12.0 * ((n + 1) - ties / (n * (n - 1)))
    if variance <= 0:
        return 1.0
    z = (u - n1 * n2 / 2.0 - 0.5) / math.sqrt(variance)
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def frames(run: dict, cache: dict) -> list[float]:
    """One run's GameThreadTime frames, read once per run name; a v2 candidate's are its members' frames pooled."""
    if "members" in run:
        return [value for member in run["members"] for value in frames(member, cache)]
    if run["name"] not in cache:
        header, data, _, _ = csv_stats.load_capture(os.path.join(RAW_DIR, run["capture"]))
        cache[run["name"]] = csv_stats.column_values(header, data, GT)
    return cache[run["name"]]


def rule_n3(reference: dict, run: dict, frame_cache: dict) -> bool:
    sample, ref = frames(run, frame_cache), frames(reference, frame_cache)
    return mann_whitney_greater(sample, ref) < N3_ALPHA and statistics.median(sample) > statistics.median(ref)


# ------------------------------------------------------------------------------------------------- v2 candidates

def combine(members: list[dict]) -> dict:
    """A v2 candidate: K_V2 runs judged as one. It has the shape of a run, so every rule works on it unchanged:
    TT reads the median of the members' medians; N1 and N2 read the mean of their means; N3 pools their frames."""
    def over(column: str, stat: str, reduce) -> float:
        return reduce([m["stats"][column][stat] for m in members])
    return {"name": "+".join(m["name"] for m in members), "config": members[0]["config"], "members": members,
            "stats": {GT: {"median": over(GT, "median", statistics.median), "mean": over(GT, "mean", statistics.mean)},
                      FT: {"mean": over(FT, "mean", statistics.mean)}}}


def candidates_v2(runs: list[dict], k: int = K_V2) -> list[dict]:
    """The v2 candidates of one batch: each configuration's runs of rounds 1..k, k+1..2k, and so on. The grouping
    follows the round numbers, which exist before any data; a group that lost a run (invalid, so not in `runs`) is
    dropped, never refilled from another round."""
    groups: dict = {}
    for run in runs:
        groups.setdefault((run["config"], (run["round"] - 1) // k), []).append(run)
    return [combine(group) for group in groups.values() if len(group) == k]


# ------------------------------------------------------------------------------------------------------ evaluation

def load_runs(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    return [r for r in manifest["runs"] if not r["priming"] and r.get("valid")]


def reference_x0(runs: list[dict], members: list[dict]) -> dict | None:
    """N1's and N3's reference run under (a): the X0 run that came last before the candidate's last run in the same
    batch (run order = manifest order) and is not one of the candidate's own runs. A candidate with no such run
    before it takes the next X0 after it instead, so every rule judges the same candidates and the rates compare like
    with like (code review, S3). `members` is one run for v1 and the K_V2 runs of a v2 candidate."""
    own = {m["name"] for m in members}
    last = max(runs.index(m) for m in members)

    def other_x0(part):
        return (r for r in part if r["config"] == "X0" and r["name"] not in own)
    return next(other_x0(reversed(runs[:last])), next(other_x0(runs[last + 1:]), None))


def baseline_runs(path: str, minimum: int = MIN_BASELINE) -> list[dict]:
    """A baseline manifest's valid X0 runs; refuses a baseline that contains injected runs or too few runs."""
    runs = load_runs(path)
    others = sorted({r["config"] for r in runs} - {"X0"})
    if others:
        raise SystemExit(f"{path}: a baseline must contain only X0 runs, found {others}")
    if len(runs) < minimum:
        raise SystemExit(f"{path}: {len(runs)} valid X0 runs; a baseline needs at least {minimum}")
    return runs


def evaluate(stored: list[dict], batches: list[list[dict]], use_frames: bool = True, k: int = 1) -> dict:
    """Verdicts of every rule on every candidate, under conditions (a) interleaved and (b) stored baseline.
    k = 1 judges every run on its own (gate v1); k = K_V2 judges the v2 candidates of every batch."""
    cache: dict = {}
    table: dict = {}

    def tally(condition: str, rule: str, run: dict, flagged: bool) -> None:
        cell = table.setdefault(condition, {}).setdefault(rule, {}).setdefault(run["config"], [0, 0])
        cell[0] += int(flagged)
        cell[1] += 1

    def judge(condition: str, baseline: list[dict], reference: dict, run: dict) -> None:
        """Every rule on one candidate, so all rules judge the same candidates and their rates compare like with like."""
        tally(condition, "TT", run, rule_tt(baseline, run, V1_STATS if k == 1 else V2_STATS)[0])
        if k == 1:
            # Not a gate of its own: the v1 rule without its p95 half, reported next to it so the effect of dropping
            # the p95 is visible on the same runs (and separable from the effect of k = 3).
            tally(condition, "TT-median", run, rule_tt(baseline, run, V2_STATS)[0])
        tally(condition, "N2", run, rule_n2(baseline, run))
        tally(condition, "N1", run, rule_n1(reference, run))
        if use_frames:
            tally(condition, "N3", run, rule_n3(reference, run, cache))

    reference_b = stored[-1]   # (b): the stored batch's last run is N1's and N3's reference
    for runs in batches:
        x0 = [r for r in runs if r["config"] == "X0"]
        for candidate in (runs if k == 1 else candidates_v2(runs, k)):
            members = candidate.get("members", [candidate])
            # (a) interleaved: the batch's X0 runs that are not the candidate's own (v1, 8-round batch: 7 for an X0
            # candidate, 8 for an injected one; v2, 12-round batch: 9 and 12; 02 section 7).
            baseline_a = [r for r in x0 if all(r is not m for m in members)]
            if len(baseline_a) >= MIN_BASELINE:   # then reference_x0 always finds another X0 run
                judge("a", baseline_a, reference_x0(runs, members), candidate)
            judge("b", stored, reference_b, candidate)
    return table


def counts(table: dict, condition: str, rule: str, config: str) -> tuple[int, int]:
    """(flagged, judged) runs of one rule and configuration; (0, 0) if none was judged."""
    flagged, total = table.get(condition, {}).get(rule, {}).get(config, [0, 0])
    return flagged, total


def has_standard_configs(table: dict) -> bool:
    """The criteria are defined on X0 and the three injected sizes; an exploratory batch has other configurations."""
    return all(counts(table, "b", "TT", config)[1] for config in ("X0",) + INJECTED)


def criteria(table: dict, unit: str = "runs") -> list[tuple[str, str, bool]]:
    """SC5-SC7 (01 section 6.4) from an evaluation table. Counts are [flagged, total]; `unit` names what was judged
    (single runs for v1, three-run decisions for v2: the thresholds are the same)."""
    def rate(condition, rule, config):
        flagged, total = counts(table, condition, rule, config)
        return flagged / total if total else float("nan")
    rows = []
    for condition, label in CONDITIONS:
        fpr = rate(condition, "TT", "X0")
        judged = counts(table, condition, "TT", "X0")[1]
        # SC5 needs at least 30 unchanged runs (01 section 6.4): a low rate on fewer runs is not a pass.
        rows.append((f"SC5{condition}", f"TT false positives, {label} baseline: {fpr:.1%} of {judged} {unit} "
                     f"(target <= 5% of >= 30)", fpr <= 0.05 and judged >= 30))
        for config, target in (("X10", 1.0), ("X05", 0.95), ("X025", 0.80)):   # 01 section 6.4, SC6
            d = rate(condition, "TT", config)
            rows.append((f"SC6{condition}", f"TT detection {config}, {label}: {d:.1%} (target >= {target:.0%})", d >= target))
        # evaluate() judges every rule on the same runs, so the rates share their denominators.
        better = all(fpr <= rate(condition, n, "X0") and all(rate(condition, "TT", c) >= rate(condition, n, c)
                                                              for c in INJECTED)
                     for n in ("N1", "N2", "N3") if n in table[condition])
        rows.append((f"SC7{condition}", f"TT no worse than N1/N2/N3 on every rate, {label}", better))
    return rows


def write_report(label: str, table: dict, notes: list[str], k: int = 1) -> str:
    unit = "runs" if k == 1 else f"decisions (each the batch's runs of {k} consecutive rounds, judged as one)"
    lines = [f"# Gate evaluation {label}", "",
             f"Counts are flagged / judged {unit}. X0 = unchanged (any flag is a false positive).", ""]
    # The standard configurations first, then any other the batches contain (exploratory spiky injections).
    present = {config for rules in table.values() for cells in rules.values() for config in cells}
    configs = [c for c in ("X0",) + INJECTED if c in present] + sorted(present - {"X0", *INJECTED})
    for condition, title in (("a", "(a) baseline = the X0 runs interleaved in the same batch"),
                             ("b", "(b) baseline = the stored batch captured earlier")):
        lines += [f"## {title}", "", "| Rule | " + " | ".join("X0 (false positives)" if c == "X0" else c for c in configs)
                  + " |", "|---" * (len(configs) + 1) + "|"]
        for rule in ("TT", "TT-median", "N1", "N2", "N3"):
            if rule in table.get(condition, {}):
                cells = []
                for config in configs:
                    flagged, total = counts(table, condition, rule, config)
                    cells.append(f"{flagged}/{total} ({flagged / total:.0%})" if total else "n/a")
                lines.append(f"| {rule} | " + " | ".join(cells) + " |")
        lines.append("")
    if has_standard_configs(table):
        lines += ["## Success criteria", "", "| # | Criterion | Pass |", "|---|---|---|"]
        lines += [f"| {key} | {text} | {'yes' if ok else '**no**'} |"
                  for key, text, ok in criteria(table, "runs" if k == 1 else "decisions")]
    lines += [""] + notes
    os.makedirs(SUMMARY_DIR, exist_ok=True)
    path = os.path.join(SUMMARY_DIR, f"{label}_gate_evaluation.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return path


# ------------------------------------------------------------------------------------------------------------ CLI

def cmd_decide(args) -> int:
    if len(args.run) not in (1, K_V2):
        raise SystemExit(f"--run takes 1 run (gate v1) or {K_V2} runs (gate v2), not {len(args.run)}")
    valid = {r["name"]: r for r in load_runs(args.candidate)}
    missing = [name for name in args.run if name not in valid]
    if missing or len(set(args.run)) != len(args.run):
        raise SystemExit(f"{missing or args.run}: not {len(args.run)} different valid, non-priming runs in {args.candidate}")
    members = [valid[name] for name in args.run]
    # Leave-out by name: a candidate taken from the baseline's own batch never judges against itself.
    baseline = [r for r in baseline_runs(args.baseline) if r["name"] not in args.run]
    if len(baseline) < MIN_BASELINE:
        raise SystemExit(f"{len(baseline)} baseline runs left without the candidate; at least {MIN_BASELINE} are needed")
    if len(members) == 1:
        flagged, detail = rule_tt(baseline, members[0], V1_STATS)
    else:
        flagged, detail = rule_tt(baseline, combine(members), V2_STATS)
    for stat, d in detail.items():
        print(f"{stat:6} GameThreadTime {d['value']:.3f} ms vs limit {d['limit']:.3f} ms"
              + (f" (median of {len(members)} runs)" if len(members) > 1 else ""))
    print("REGRESSION" if flagged else "pass")
    return 3 if flagged else 0


def cmd_evaluate(args) -> int:
    stored = baseline_runs(args.stored)
    batches = [load_runs(path) for path in args.batches]
    table = evaluate(stored, batches, k=args.k)
    notes = [f"Stored baseline: `{os.path.basename(args.stored)}` ({len(stored)} valid runs). Evaluation batches: "
             + ", ".join(f"`{os.path.basename(p)}`" for p in args.batches) + ".",
             f"Rule parameters fixed before the data: Z = {Z}, floor = {FLOOR_MS} ms, N1 ratio {N1_RATIO}, "
             f"N2 {N2_SIGMAS} sd, N3 alpha {N3_ALPHA}; TT judges the "
             + ("median and the p95 of one run." if args.k == 1 else f"median of {args.k} runs' medians (no p95).")]
    if args.k == 1:
        notes.append("`TT-median` is the v1 rule without its p95 half. It is not a pre-registered gate: it shows, on "
                     "the same runs, what dropping the p95 changes.")
    print(write_report(args.label, table, notes, args.k))
    if has_standard_configs(table):
        for key, text, ok in criteria(table, "runs" if args.k == 1 else "decisions"):
            print(f"{key}: {'PASS' if ok else 'FAIL'}  {text}")
    return 0


def cmd_selftest(_args) -> int:
    ok = True
    # Robust limit: median 5.0, MAD 0.02 -> 3 * 1.4826 * 0.02 = 0.0890 < floor, so limit = 5.10.
    values = [4.98, 5.00, 5.02, 5.00, 4.99, 5.01, 5.00]
    ok &= abs(robust_limit(values) - 5.10) < 1e-9
    # A wide spread: MAD 0.1 -> 0.44478 > floor.
    ok &= abs(robust_limit([4.8, 4.9, 5.0, 5.1, 5.2]) - (5.0 + 3 * 1.4826 * 0.1)) < 1e-9
    # Mann-Whitney: identical samples give p about 0.5; a clear shift gives p near 0; reversed gives p near 1.
    base = [float(i % 10) for i in range(200)]
    ok &= 0.4 < mann_whitney_greater(base, base) < 0.6
    ok &= mann_whitney_greater([v + 5 for v in base], base) < 1e-6
    ok &= mann_whitney_greater(base, [v + 5 for v in base]) > 0.999

    def run(name, config, med, p95, mean):
        return {"name": name, "config": config, "stats": {GT: {"median": med, "p95": p95, "mean": mean},
                                                          FT: {"mean": mean + 0.05}}}
    baseline = [run(f"b{i}", "X0", 5.0 + 0.01 * (i % 3), 5.5, 5.05) for i in range(10)]
    ok &= rule_tt(baseline, run("c", "X0", 5.03, 5.52, 5.06))[0] is False
    ok &= rule_tt(baseline, run("c", "X10", 6.0, 6.5, 6.05))[0] is True
    ok &= rule_tt(baseline, run("c", "X025", 5.26, 5.76, 5.30))[0] is True
    ok &= rule_n1(baseline[0], run("c", "X10", 6.0, 6.5, 6.05)) is True
    ok &= rule_n1(baseline[0], run("c", "X025", 5.26, 5.76, 5.30)) is False   # +5% of ~5.1 ms is ~0.26 ms
    table = evaluate(baseline, [[run("x", "X0", 5.0, 5.5, 5.05), run("y", "X10", 6.0, 6.5, 6.05)]], use_frames=False)
    ok &= table["b"]["TT"]["X0"] == [0, 1] and table["b"]["TT"]["X10"] == [1, 1]
    # (a): a run before the batch's first X0 takes the next X0 as its reference, so every rule judges every run.
    batch = [run("i", "X10", 6.0, 6.5, 6.05)] + [run(f"x{i}", "X0", 5.0 + 0.01 * i, 5.5, 5.05) for i in range(5)]
    ok &= reference_x0(batch, [batch[0]]) is batch[1] and reference_x0(batch, [batch[2]]) is batch[1]
    table = evaluate(baseline, [batch], use_frames=False)
    ok &= all(table["a"][n]["X10"][1] == 1 and table["a"][n]["X0"][1] == 5 for n in ("TT", "N1", "N2"))
    # SC5 is not met on fewer than 30 unchanged runs, even with no false positive.
    ok &= criteria(table)[0][2] is False
    # TT-median ignores the p95: a run with only its p95 over the limit is flagged by TT and not by TT-median.
    table = evaluate(baseline, [[run("p", "X0", 5.0, 9.0, 5.05)]], use_frames=False)
    ok &= table["b"]["TT"]["X0"] == [1, 1] and table["b"]["TT-median"]["X0"] == [0, 1]

    # Gate v2. A batch of 6 rounds x (X0, X10), X0 first in every round; round 2's X0 is a 5.9 ms outlier.
    def round_run(config, r, med):
        return dict(run(f"{config}_r{r}", config, med, med + 0.5, med + 0.05), round=r)
    v2 = [round_run(c, r, m) for r in range(1, 7)
          for c, m in (("X0", 5.9 if r == 2 else 5.0 + 0.01 * r), ("X10", 6.0 + 0.01 * r))]
    made = candidates_v2(v2)
    ok &= [c["name"] for c in made] == ["X0_r1+X0_r2+X0_r3", "X10_r1+X10_r2+X10_r3",
                                        "X0_r4+X0_r5+X0_r6", "X10_r4+X10_r5+X10_r6"]
    # The median of three ignores the outlier (5.01, 5.9, 5.03 -> 5.03); the mean of the three means does not.
    ok &= abs(made[0]["stats"][GT]["median"] - 5.03) < 1e-9
    ok &= abs(made[0]["stats"][GT]["mean"] - (5.06 + 5.95 + 5.08) / 3) < 1e-9
    # A lost run drops its whole group: without X0_r5 only one X0 candidate is left.
    ok &= [c["name"] for c in candidates_v2([r for r in v2 if r["name"] != "X0_r5"]) if c["config"] == "X0"] == \
        ["X0_r1+X0_r2+X0_r3"]
    # Reference under (a): never one of the candidate's own runs. The first X0 candidate has no X0 before it that
    # isn't its own, so it takes the next one (round 4's); the first X10 candidate takes the X0 run just before
    # its last run, which is round 3's.
    ok &= reference_x0(v2, made[0]["members"])["name"] == "X0_r4"
    ok &= reference_x0(v2, made[1]["members"])["name"] == "X0_r3"
    table = evaluate(baseline, [v2], use_frames=False, k=K_V2)
    # (a): an X0 candidate has 3 other X0 runs as its baseline, an X10 candidate all 6; no TT-median row for v2.
    ok &= table["a"]["TT"] == {"X0": [0, 2], "X10": [2, 2]} and table["b"]["TT"] == {"X0": [0, 2], "X10": [2, 2]}
    ok &= "TT-median" not in table["a"]
    # The single-run rule on the same batch flags the outlier run; the v2 decision that contains it does not.
    ok &= evaluate(baseline, [v2], use_frames=False)["b"]["TT"]["X0"] == [1, 6]
    print("selftest:", "ok" if ok else "FAILED")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    decide = sub.add_parser("decide")
    decide.add_argument("--baseline", required=True)
    decide.add_argument("--candidate", required=True)
    decide.add_argument("--run", required=True, nargs="+",
                        help=f"one run name (gate v1) or {K_V2} run names (gate v2)")
    evaluate_cmd = sub.add_parser("evaluate")
    evaluate_cmd.add_argument("--stored", required=True)
    evaluate_cmd.add_argument("--batches", nargs="+", required=True)
    evaluate_cmd.add_argument("--label", default="gate")
    evaluate_cmd.add_argument("--k", type=int, default=1, choices=(1, K_V2),
                              help=f"runs per decision: 1 = gate v1, {K_V2} = gate v2")
    sub.add_parser("selftest")
    args = parser.parse_args(argv)
    return {"decide": cmd_decide, "evaluate": cmd_evaluate, "selftest": cmd_selftest}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
