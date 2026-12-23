"""Tie ranges on larger networks, where enumeration is impossible.

A network of k blocks has 12k assets and 8k flows. The partial planner's optimal
value is found first. With that value held fixed, further integer programs give
the best and the worst complete-graph outcome among all of its optima. Only
solutions proven optimal by HiGHS are kept.
"""
import argparse
import json
import time
from pathlib import Path
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix
from .model import WIRE_MBPS
from .staged import instance, bundles, SCENARIOS
from .experiment import bootstrap_ci

TIE_TOL = 1e-6
BLOCK = 12
HIDDEN = (2, 3, 9, 11)  # positions within a block that a partial inventory can miss


def network(seed, blocks, cross=0.25, omit=0.55):
    """Join reference instances and add some dependencies between blocks."""
    if blocks == 1:
        return instance(seed)
    rng = np.random.default_rng(90000 + seed)
    assets, flows, release = [], [], []
    for b in range(blocks):
        part = instance(1000 * b + seed)
        assets += [{**a, "id": f"{b}-{a['id']}"} for a in part["assets"]]
        release += part["release"]
        for f in part["flows"]:
            flows.append({**f, "id": f"{b}-{f['id']}", "assets": [i + b * BLOCK for i in f["assets"]],
                          "static_assets": [i + b * BLOCK for i in f["static_assets"]]})
    for n, f in enumerate(flows):
        if rng.random() < cross:
            own = n // 8
            other = int(rng.choice([b for b in range(blocks) if b != own]))
            i = other * BLOCK + int(rng.integers(BLOCK))
            f["assets"] = sorted(set(f["assets"]) | {i})
            if i % BLOCK not in HIDDEN or rng.random() >= omit:
                f["static_assets"] = sorted(set(f["static_assets"]) | {i})
    total = sum(a["cost"] for a in assets)
    return {"seed": seed, "assets": assets, "flows": flows, "release": release,
            "budgets": [int(total * q) for q in (.20, .20, .25)]}


class Model:
    """Sparse three-wave program carrying both the seen and the complete bundles."""

    def __init__(self, ins, overhead):
        self.ins, self.n, self.T = ins, len(ins["assets"]), len(ins["budgets"])
        self.full, self.seen = bundles(ins), bundles(ins, True)
        n, T = self.n, self.T
        self.width = n + len(self.full) + len(self.seen)
        self.dim = T * self.width + 1
        self.z = self.dim - 1
        self.rows, self.lo, self.hi = [], [], []
        self.ub = np.ones(self.dim)
        self.ub[self.z] = np.inf
        assets = ins["assets"]
        for t in range(T):
            cost = {self.x(t, i): a["cost"] for i, a in enumerate(assets)}
            for i, a in enumerate(assets):
                if t:
                    cost[self.x(t - 1, i)] = -a["cost"]
                    self.add({self.x(t, i): 1, self.x(t - 1, i): -1}, lo=0)
                if ins["release"][i] > t:
                    self.ub[self.x(t, i)] = 0
            self.add(cost, hi=ins["budgets"][t])
            for f in ins["flows"]:
                use = {i: overhead[assets[i]["kind"]] for i in f["assets"]}
                self.add({self.x(t, i): u + 8 * b / WIRE_MBPS for i, (u, b) in use.items()}, hi=f["headroom_us"])
                self.add({self.x(t, i): b for i, (u, b) in use.items()}, hi=f["headroom_bytes"])
            for offset, group in ((n, self.full), (n + len(self.full), self.seen)):
                for j, (members, _) in enumerate(group):
                    y = t * self.width + offset + j
                    for i in members:
                        self.add({y: 1, self.x(t, i): -1}, hi=0)
                    self.add({y: 1, **{self.x(t, i): -1 for i in members}}, lo=1 - len(members))

    def x(self, t, i):
        return t * self.width + i

    def exposure(self, s, seen):
        """Coefficients and constant of the mean exposure in scenario s."""
        group = self.seen if seen else self.full
        offset = self.n + (len(self.full) if seen else 0)
        coeff = {t * self.width + offset + j: -w[s] / self.T
                 for t in range(self.T) for j, (_, w) in enumerate(group)}
        return coeff, float(sum(w[s] for _, w in group))

    def add(self, coeff, lo=-np.inf, hi=np.inf):
        self.rows.append(coeff)
        self.lo.append(lo)
        self.hi.append(hi)

    def solve(self, objective, extra=(), limit=120):
        rows, lo, hi = self.rows + [e[0] for e in extra], self.lo + [e[1] for e in extra], self.hi + [e[2] for e in extra]
        data, ri, ci = [], [], []
        for r, coeff in enumerate(rows):
            for c, v in coeff.items():
                ri.append(r)
                ci.append(c)
                data.append(v)
        c = np.zeros(self.dim)
        for k, v in objective.items():
            c[k] = v
        integer = np.ones(self.dim)
        integer[self.z] = 0
        out = milp(c, integrality=integer, bounds=Bounds(np.zeros(self.dim), self.ub),
                   constraints=LinearConstraint(csr_matrix((data, (ri, ci)), shape=(len(rows), self.dim)), lo, hi),
                   options={"mip_rel_gap": 0.0, "time_limit": limit})
        if out.status != 0:
            raise TimeoutError(out.message)
        return out.x

    def chosen(self, sol):
        return np.array([[sol[self.x(t, i)] > .5 for i in range(self.n)] for t in range(self.T)])

    def score(self, plan, seen=False):
        """Exposure per scenario and wave, recomputed from the plan itself."""
        group = self.seen if seen else self.full
        return np.array([sum((w for members, w in group if not plan[t, members].all()), np.zeros(len(SCENARIOS)))
                         for t in range(self.T)])

    def minimise_worst(self, seen, extra=(), limit=120):
        rows = []
        for s in range(len(SCENARIOS)):
            coeff, const = self.exposure(s, seen)
            rows.append(({self.z: 1, **{k: -v for k, v in coeff.items()}}, const, np.inf))
        return self.chosen(self.solve({self.z: 1}, list(extra) + rows, limit))


def myopic(model, overhead, limit=120, spend=False, order=None):
    """One wave at a time: least worst-scenario exposure, then least (or most) cost."""
    ins, n = model.ins, model.n
    one = {**ins, "release": [0] * n, "budgets": [0]}
    previous = np.zeros(n, dtype=bool)
    plan = []
    for t, budget in enumerate(ins["budgets"]):
        spent = sum(a["cost"] for a, on in zip(ins["assets"], previous) if on)
        step = Model({**one, "budgets": [int(spent) + budget]}, overhead)
        for i in range(n):
            if ins["release"][i] > t and not previous[i]:
                step.ub[step.x(0, i)] = 0
            if previous[i]:
                step.add({step.x(0, i): 1}, lo=1)
        best = step.score(step.minimise_worst(False, limit=limit)).max()
        rows = []
        for s in range(len(SCENARIOS)):
            coeff, const = step.exposure(s, False)
            rows.append((coeff, -np.inf, best - const + TIE_TOL))
        cheap = step.chosen(step.solve({step.x(0, i): (-a["cost"] if spend else a["cost"]) for i, a in enumerate(ins["assets"])}, rows, limit))
        if order is not None:  # fixed weights pick one plan, so the solver cannot
            price = {step.x(0, i): a["cost"] for i, a in enumerate(ins["assets"])}
            value = sum(a["cost"] for a, on in zip(ins["assets"], cheap[0]) if on)
            fixed = (price, value - TIE_TOL, np.inf) if spend else (price, -np.inf, value + TIE_TOL)
            cheap = step.chosen(step.solve({step.x(0, i): float(order[i]) for i in range(n)}, rows + [fixed], limit))
        previous = cheap[0]
        plan.append(previous.copy())
    return np.array(plan)


def analyse(ins, overhead, limit=120):
    m = Model(ins, overhead)
    base = m.score(np.zeros((m.T, m.n), dtype=bool))[0].max()
    reduction = lambda plan: float(100 * (base - m.score(plan).mean(axis=0).max()) / base)
    full = m.minimise_worst(False, limit=limit)
    first = m.minimise_worst(True, limit=limit)
    target = m.score(first, True).mean(axis=0).max()
    tied = []
    for s in range(len(SCENARIOS)):
        coeff, const = m.exposure(s, True)
        tied.append((coeff, -np.inf, target - const + TIE_TOL))
    best = m.minimise_worst(False, tied, limit)
    worst = []
    for s in range(len(SCENARIOS)):
        coeff, _ = m.exposure(s, False)
        worst.append(m.chosen(m.solve({k: -v for k, v in coeff.items()}, tied, limit)))
    for plan in [best] + worst:
        assert m.score(plan, True).mean(axis=0).max() <= target + 1e-4
    return {"full": reduction(full), "myopic": reduction(myopic(m, overhead, limit)),
            "best_tie": reduction(best), "worst_tie": min(reduction(p) for p in worst)}


def summarise(rows):
    out = {"n": len(rows)}
    full = np.array([r["full"] for r in rows])
    out["full_mean"] = float(full.mean())
    for key in ("myopic", "best_tie", "worst_tie"):
        gap = full - np.array([r[key] for r in rows])
        out[key + "_loss"] = float(gap.mean())
        out[key + "_ci95"] = bootstrap_ci(gap)
    diff = np.array([r["myopic"] - r["best_tie"] for r in rows])  # visibility loss minus lookahead loss
    out["best_tie_minus_myopic"] = float(diff.mean())
    out["best_tie_minus_myopic_ci95"] = bootstrap_ci(diff)
    out["networks_with_outcome_spread"] = sum(r["best_tie"] - r["worst_tie"] > 1e-4 for r in rows)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("results/v3/scale"))
    p.add_argument("--calibration", type=Path, default=Path("results/overhead.json"))
    p.add_argument("--blocks", type=int, nargs="+", default=[1, 2, 4, 8])
    p.add_argument("--seeds", type=int, default=100)
    p.add_argument("--limit", type=int, default=120)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    o = json.loads(a.calibration.read_text())
    for k in a.blocks:
        rows, skipped, start = [], [], time.time()
        for seed in range(a.seeds):
            try:
                rows.append({"seed": seed, **analyse(network(seed, k), o, a.limit)})
            except TimeoutError:
                skipped.append(seed)
            print(f"blocks={k} seed={seed} done={len(rows)} skipped={len(skipped)} t={time.time()-start:.0f}s", flush=True)
        report = {"assets": 12 * k, "flows": 8 * k, "skipped_seeds": skipped,
                  "seconds": round(time.time() - start), **summarise(rows)}
        (a.out / f"blocks{k}.json").write_text(json.dumps({"summary": report, "rows": rows}, indent=1) + "\n")
        print(json.dumps(report))


if __name__ == "__main__":
    main()
