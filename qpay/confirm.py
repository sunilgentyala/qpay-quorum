"""Confirmatory run fixed in docs/CONFIRMATORY_PLAN.md."""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import numpy as np
from .exact3 import variant
from .experiment import bootstrap_ci
from .generators import network, FAMILIES, EXTRA
from .rules import analyse, recorded_consumers, RULES
from .scale import Model, myopic, TIE_TOL
from .staged import SCENARIOS


def small(seed, family, overhead):
    ins = variant(seed) if family == "reference" else network(family, seed)
    return {"seed": seed, **analyse(ins, overhead, seed=seed)}


def large(seed, family, overhead, assets=48, limit=120):
    """Integer-program route: hold the partial optimum, then apply each rule."""
    try:
        ins = network(family, seed, assets)
        m = Model(ins, overhead)
        base = m.score(np.zeros((m.T, m.n), dtype=bool))[0].max()
        reduction = lambda plan: float(100 * (base - m.score(plan).mean(axis=0).max()) / base)
        full = m.minimise_worst(False, limit=limit)
        target = m.score(m.minimise_worst(True, limit=limit), True).mean(axis=0).max()
        tied = []
        for s in range(len(SCENARIOS)):
            coeff, const = m.exposure(s, True)
            tied.append((coeff, -np.inf, target - const + TIE_TOL))

        def ends(extra):
            best = m.minimise_worst(False, extra, limit)
            worst = []
            for s in range(len(SCENARIOS)):
                coeff, _ = m.exposure(s, False)
                worst.append(m.chosen(m.solve({k: -v for k, v in coeff.items()}, extra, limit)))
            return reduction(best), min(reduction(p) for p in worst)

        cost = {m.x(t, i): a["cost"] for t in range(m.T) for i, a in enumerate(ins["assets"])}
        weight = 1.0 / (1 + recorded_consumers(ins))
        documented = {m.x(t, i): float(weight[i]) for t in range(m.T) for i in range(m.n)}

        def narrowed(rows, coeff, sense):
            """Add the row that keeps only schedules optimal for sense * coeff."""
            plan = m.chosen(m.solve({k: -sense * v for k, v in coeff.items()}, rows, limit))
            value = sum(v * plan[k // m.width, k % m.width] for k, v in coeff.items())
            bound = (coeff, value - TIE_TOL, np.inf) if sense > 0 else (coeff, -np.inf, value + TIE_TOL)
            return rows + [bound]

        order = np.random.default_rng(80000 + seed).random(m.n)
        one_wave = lambda spend: reduction(myopic(m, overhead, limit, spend=spend, order=order))
        out = {"seed": seed, "full": reduction(full), "myopic_least_cost": one_wave(False),
               "myopic_spend": one_wave(True), "rules": {}}
        out["best_tie"], out["worst_tie"] = ends(tied)
        spend = narrowed(tied, cost, 1)
        for name, rows in (("least_cost", narrowed(tied, cost, -1)), ("spend", spend),
                           ("least_documented", narrowed(tied, documented, 1)),
                           ("spend_then_documented", narrowed(spend, documented, 1))):
            best, worst = ends(rows)
            out["rules"][name] = {"best": best, "worst": worst}
        return out
    except TimeoutError:
        return {"seed": seed, "skipped": True}


def gap(rows, get):
    v = np.array([r["full"] - get(r) for r in rows])
    return [round(float(v.mean()), 3), [round(x, 3) for x in bootstrap_ci(v)]]


def paired(rows, a, b):
    v = np.array([a(r) - b(r) for r in rows])
    return [round(float(v.mean()), 3), [round(x, 3) for x in bootstrap_ci(v)]]


def summarise(rows, assets):
    rows = [r for r in rows if not r.get("skipped")]
    key = "mean" if assets == 12 else "worst"
    loss = lambda name: lambda r: r["full"] - r["rules"][name][key]
    out = {"n": len(rows), "assets": assets, "rule_value": key,
           "best_tie": gap(rows, lambda r: r["best_tie"]), "worst_tie": gap(rows, lambda r: r["worst_tie"]),
           "myopic_least_cost": gap(rows, lambda r: r["myopic_least_cost"]),
           "rules": {n: gap(rows, lambda r, n=n: r["rules"][n][key]) for n in RULES if n in rows[0]["rules"]},
           "spread": sum(r["best_tie"] - r["worst_tie"] > 1e-4 for r in rows),
           "H1_worst_minus_best": paired(rows, lambda r: r["best_tie"], lambda r: r["worst_tie"]),
           "H2_least_cost_minus_primary": paired(rows, loss("least_cost"), loss("least_documented")),
           "H3_primary_minus_myopic": paired(rows, loss("least_documented"), lambda r: r["full"] - r["myopic_least_cost"])}
    if assets == 12:
        out["rules_worst"] = {n: gap(rows, lambda r, n=n: r["rules"][n]["worst"]) for n in RULES}
        out["myopic_range"] = [gap(rows, lambda r: r["myopic_best"]), gap(rows, lambda r: r["myopic_worst"])]
        for a in ("audit_flips", "audit_random"):
            out[a] = {k: gap(rows, lambda r, a=a, k=k: r[a][k]) for k in ("worst", "best", "rule")}
        out["H4_random_minus_flips_worst"] = paired(rows, lambda r: r["audit_flips"]["worst"], lambda r: r["audit_random"]["worst"])
        hit = sum(len(set(r["flips"]) & set(r["hidden"])) for r in rows)
        out["detector_precision"] = round(hit / max(1, sum(len(r["flips"]) for r in rows)), 3)
        out["detector_recall"] = round(hit / max(1, sum(len(r["hidden"]) for r in rows)), 3)
        out["hidden_share"] = round(sum(len(r["hidden"]) for r in rows) / (assets * len(rows)), 3)
        h = lambda k: gap([{**r, "full": r["hndl"]["full"]} for r in rows], lambda r: r["hndl"][k])
        out["hndl"] = {k: h(k) for k in ("best_tie", "worst_tie", "rule")}
    return out


def review(rows, assets):
    """Quantities added after review; see the plan addendum."""
    rows = [r for r in rows if not r.get("skipped")]
    keys = ("mean", "worst") if assets == 12 else ("worst",)
    value = (lambda r: r["myopic_spend"]["mean"]) if assets == 12 else (lambda r: r["myopic_spend"])
    rule = lambda r, n, k: r["full"] - r["rules"][n][k]
    out = {"myopic_spend": gap(rows, value),
           "primary_minus_myopic_spend": paired(rows, lambda r: rule(r, "least_documented", "mean" if assets == 12 else "worst"), lambda r: r["full"] - value(r)),
           "spend_minus_documented": {k: paired(rows, lambda r: rule(r, "spend", k), lambda r: rule(r, "least_documented", k)) for k in keys}}
    if assets != 12:
        return out
    out["members"] = {n: round(float(np.mean([r["rules"][n]["members"] for r in rows])), 2) for n in RULES}
    out["audit_size"] = round(float(np.mean([len(r["flips"]) for r in rows])), 2)
    out["audit_size_when_listed"] = round(float(np.mean([len(r["flips"]) for r in rows if r["flips"]])), 2)
    out["audit_random_minus_flips"] = {k: paired(rows, lambda r: r["audit_flips"][k], lambda r: r["audit_random"][k]) for k in ("worst", "rule", "best")}
    p = [r["proposition"] for r in rows if r["proposition"]]
    out["proposition"] = {"networks": len(p), "condition_holds": sum(x["holds"] for x in p),
                          "mean_gap": round(float(np.mean([x["gap"] for x in p])), 3),
                          "mean_bound": round(float(np.mean([x["bound"] for x in p])), 3)}
    loss = lambda n: (lambda r: rule(r, n, "mean"))
    tests = {"H1": [r["best_tie"] - r["worst_tie"] for r in rows],
             "H2": [loss("least_cost")(r) - loss("least_documented")(r) for r in rows],
             "H3": [loss("least_documented")(r) - (r["full"] - r["myopic_least_cost"]) for r in rows],
             "H4": [r["audit_flips"]["worst"] - r["audit_random"]["worst"] for r in rows]}
    rng = np.random.default_rng(9901)
    out["decision"] = {}
    for name, v in tests.items():
        v = np.array(v)
        means = np.concatenate([v[rng.integers(0, len(v), (5000, len(v)))].mean(axis=1) for _ in range(20)])
        low = float(np.quantile(means, 0.05 / 16))
        out["decision"][name] = {"mean": round(float(v.mean()), 3), "lower": round(low, 3), "supported": bool(low > 0)}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assets", type=int, choices=(12, 48), default=12)
    p.add_argument("--out", type=Path, default=Path("results/v4"))
    p.add_argument("--calibration", type=Path, default=Path("results/overhead.json"))
    p.add_argument("--workers", type=int, default=8)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    overhead = json.loads(a.calibration.read_text())
    jobs = [("reference", 1000, 20000)] + [(f, 500, 20000) for f in FAMILIES] if a.assets == 12 else [(f, 100, 20000) for f in FAMILIES]
    jobs += [(f, 500 if a.assets == 12 else 100, 30000) for f in EXTRA]
    with ProcessPoolExecutor(a.workers) as pool:
        for family, n, first in jobs:
            start = time.time()
            fn = partial(small if a.assets == 12 else large, family=family, overhead=overhead)
            rows = list(pool.map(fn, range(first, first + n), chunksize=2))
            summary = {"family": family, "skipped": [r["seed"] for r in rows if r.get("skipped")],
                       **summarise(rows, a.assets), "review": review(rows, a.assets)}
            (a.out / f"{family}_{a.assets}.json").write_text(json.dumps({"summary": summary, "rows": rows}) + "\n")
            print(json.dumps(summary), f"seconds={time.time() - start:.0f}", flush=True)


if __name__ == "__main__":
    main()
