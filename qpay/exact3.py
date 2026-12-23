"""Exhaustive, solver-free three-wave planner with explicit tie analysis.

Every feasible nested schedule m0 <= m1 <= m2 is enumerated. This certifies the
MILP optimum and shows how much a partial-inventory result depends on which of
several equally scoring plans a solver happens to return.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from .model import make_instance
from .staged import instance as reference_instance, tables, myopic, solve, SCENARIOS
from .experiment import bootstrap_ci

TOL = 1e-9


def variant(seed, omit=0.55, budget_scale=1.0):
    """Reference instance, optionally with another omission probability or budget."""
    ins = reference_instance(seed)
    base = make_instance(seed)
    rng = np.random.default_rng(60000 + seed)  # same stream as staged.instance
    n = len(ins["assets"])
    for f, orig in zip(ins["flows"], base["flows"]):
        p = list(orig["assets"])
        if rng.random() < .5:
            candidate = list(set(range(n)) - set(p))
            if candidate:
                p.append(int(rng.choice(sorted(candidate))))
        elif len(p) > 2:
            p.pop(int(rng.integers(len(p))))
        p.sort()
        assert p == f["assets"]
        f["static_assets"] = [i for i in p if i not in (2, 3, 9, 11) or rng.random() >= omit]
    ins["budgets"] = [int(b * budget_scale) for b in ins["budgets"]]
    return ins


def chains(ins, overhead):
    """All feasible nested three-wave schedules as an (N, 3) array of masks."""
    x, c, r, within = tables(ins, overhead)
    idx = np.arange(len(x))
    release = np.array(ins["release"])
    allowed = [within & ~np.any(x & (release > t), axis=1) for t in range(3)]

    def step(prev, t):
        return idx[allowed[t] & ((idx & prev) == prev) & (c - c[prev] <= ins["budgets"][t])]

    cache1, cache2, out = {}, {}, []
    for m0 in step(0, 0):
        m0 = int(m0)
        for m1 in cache1.setdefault(m0, step(m0, 1)):
            m1 = int(m1)
            if m1 not in cache2:
                cache2[m1] = step(m1, 2)
            s = cache2[m1]
            block = np.empty((len(s), 3), dtype=np.int32)
            block[:, 0], block[:, 1], block[:, 2] = m0, m1, s
            out.append(block)
    return np.concatenate(out), c


def scores(ins, overhead, ch, observed):
    r = tables(ins, overhead, observed)[2]
    return ((r[ch[:, 0]] + r[ch[:, 1]] + r[ch[:, 2]]) / 3).max(axis=1), float(r[0].max()), r


def canonical_pick(ch, cost, members):
    """Lower cumulative cost, then lexicographically smaller mask sequence."""
    s = ch[members]
    total = cost[s].sum(axis=1)
    return int(members[np.lexsort((s[:, 2], s[:, 1], s[:, 0], total))[0]])


def analyse(ins, overhead):
    ch, cost = chains(ins, overhead)
    full, base, r_full = scores(ins, overhead, ch, False)
    part = scores(ins, overhead, ch, True)[0]
    red = 100 * (base - full) / base
    terminal = 100 * (base - r_full[ch[:, 2]].max(axis=1)) / base
    out = {"feasible_schedules": int(len(ch))}
    for name, obj in (("joint_lookahead", full), ("partial_lookahead", part)):
        tied = np.flatnonzero(obj <= obj.min() + TOL)
        pick = canonical_pick(ch, cost, tied)
        out[name] = {"reduction_pct": float(red[pick]), "terminal_reduction_pct": float(terminal[pick]),
                     "tied_optima": int(len(tied)), "best_tie_pct": float(red[tied].max()),
                     "worst_tie_pct": float(red[tied].min()), "masks": ch[pick].tolist()}
    m = myopic(ins, overhead)
    r_m = r_full[m]
    out["joint_myopic"] = {"reduction_pct": float(100 * (base - r_m.mean(axis=0).max()) / base),
                           "terminal_reduction_pct": float(100 * (base - r_m[-1].max()) / base), "masks": m}
    out["exhaustive_objective"] = float(full.min())
    return out


def summarise(rows):
    def col(method, key="reduction_pct"):
        return np.array([r[method][key] for r in rows])
    ref = col("joint_lookahead")
    out = {"n": len(rows)}
    for m in ("joint_lookahead", "joint_myopic", "partial_lookahead"):
        v = col(m)
        out[m] = {"mean": float(v.mean()), "ci95": bootstrap_ci(v), "gap_pp": float((ref - v).mean()),
                  "gap_ci95": bootstrap_ci(ref - v), "terminal_mean": float(col(m, "terminal_reduction_pct").mean())}
    for key in ("best_tie_pct", "worst_tie_pct"):
        v = col("partial_lookahead", key)
        out["partial_" + key] = {"mean": float(v.mean()), "gap_pp": float((ref - v).mean()),
                                 "gap_ci95": bootstrap_ci(ref - v)}
    ties = col("partial_lookahead", "tied_optima")
    spread = col("partial_lookahead", "best_tie_pct") - col("partial_lookahead", "worst_tie_pct")
    out["partial_median_ties"] = float(np.median(ties))
    out["partial_networks_with_outcome_spread"] = int((spread > 1e-6).sum())
    out["median_feasible_schedules"] = float(np.median([r["feasible_schedules"] for r in rows]))
    return out


def run(out, calibration, seeds, omit=0.55, budget_scale=1.0):
    o = json.loads(Path(calibration).read_text())
    rows = [{"seed": s, **analyse(variant(s, omit, budget_scale), o)} for s in range(seeds)]
    return rows, summarise(rows)


def certify_milp(overhead, rows):
    """Largest difference between MILP and exhaustive objectives on the complete graph."""
    worst = 0.
    for row in rows:
        ins = reference_instance(row["seed"])
        seq = solve(ins, overhead)
        r = tables(ins, overhead)[2]
        worst = max(worst, abs(float(r[seq].mean(axis=0).max()) - row["exhaustive_objective"]))
    return worst


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("results/v3"))
    p.add_argument("--calibration", type=Path, default=Path("results/overhead.json"))
    p.add_argument("--seeds", type=int, default=36)
    p.add_argument("--extended-seeds", type=int, default=200)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    def write(name, value):
        (a.out / name).write_text(json.dumps(value, indent=1, sort_keys=True, allow_nan=False) + "\n")

    rows, summary = run(a.out, a.calibration, a.seeds)
    error = certify_milp(json.loads(a.calibration.read_text()), rows)
    assert error < 1e-6, error
    summary["max_milp_vs_exhaustive_error"] = error
    write("exact_rows.json", rows)
    cal = json.loads(a.calibration.read_text())
    write("single_wave_ties.json", single_wave_ties(cal))
    write("single_wave_ties_extended.json", single_wave_ties(cal, seeds=a.extended_seeds))
    write("exact_summary.json", summary)
    write("extended_summary.json", run(a.out, a.calibration, a.extended_seeds)[1])
    write("omission_sweep.json", [{"omit": q, **run(a.out, a.calibration, a.extended_seeds, omit=q)[1]}
                                  for q in (0.0, 0.25, 0.55, 0.85, 1.0)])
    write("budget_sweep.json", [{"budget_scale": b, **run(a.out, a.calibration, a.extended_seeds, budget_scale=b)[1]}
                                for b in (0.5, 0.75, 1.0, 1.5, 2.0)])
    print(f"PASS exhaustive three-wave analysis; MILP error {error:.2e}")



def single_wave_ties(overhead, seeds=40, fractions=(.35, .55, .75)):
    """Same tie analysis for the single-tranche partial-inventory planner."""
    from .model import build_tables, feasible, optimal
    out = []
    for q in fractions:
        rows = []
        for seed in range(seeds):
            ins = make_instance(seed)
            gate = [a["ready"] for a in ins["assets"]]
            truth = build_tables(ins, overhead)
            seen = build_tables(ins, overhead, observed=True)
            budget = int(sum(a["cost"] for a in ins["assets"]) * q)
            ok = np.flatnonzero(feasible(seen, budget, gate))
            score = seen[2][ok].max(axis=1)
            tied = ok[score <= score.min() + TOL]
            base = float(truth[2][0].max())
            red = 100 * (base - truth[2][tied].max(axis=1)) / base
            full = truth[2][optimal(truth, budget, gate)].max()
            pick = truth[2][optimal(seen, budget, gate)].max()
            exact = 100 * (base - full) / base
            rows.append((exact - 100 * (base - pick) / base, exact - red.max(), exact - red.min(), len(tied)))
        v = np.array(rows)
        out.append({"budget_fraction": q, "reported_gap_pp": float(v[:, 0].mean()),
                    "best_tie_gap_pp": float(v[:, 1].mean()), "best_tie_ci95": bootstrap_ci(v[:, 1]),
                    "worst_tie_gap_pp": float(v[:, 2].mean()), "worst_tie_ci95": bootstrap_ci(v[:, 2])})
    return out

if __name__ == "__main__":
    main()
