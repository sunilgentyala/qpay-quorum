"""Implementable tie-break rules, myopic tie range, a flip detector and an HNDL variant.

Everything a rule or the detector uses comes from the partial inventory, costs and
budgets. The complete graph is used only to score the result.
"""
import numpy as np
from .staged import tables, bundles, SCENARIOS
from .exact3 import chains

TOL = 1e-9
RULES = ("random", "least_cost", "spend", "least_documented", "spend_then_documented")


def bits(masks, n):
    return ((np.asarray(masks)[..., None] >> np.arange(n)) & 1).astype(float)


def recorded_consumers(ins):
    return np.array([sum(i in f["static_assets"] for f in ins["flows"]) for i in range(len(ins["assets"]))])


def true_reduction(ins, overhead, ch):
    r = tables(ins, overhead)[2]
    base = float(r[0].max())
    return 100 * (base - ((r[ch[:, 0]] + r[ch[:, 1]] + r[ch[:, 2]]) / 3).max(axis=1)) / base


def tied_set(ins, overhead, ch):
    r = tables(ins, overhead, True)[2]
    part = ((r[ch[:, 0]] + r[ch[:, 1]] + r[ch[:, 2]]) / 3).max(axis=1)
    return np.flatnonzero(part <= part.min() + TOL)


def rule_members(ins, ch, cost, tied, rule):
    """Members of the tied set that a rule cannot separate any further."""
    if rule == "random":
        return tied
    spend = cost[ch[tied]].sum(axis=1).astype(float)
    weight = 1.0 / (1 + recorded_consumers(ins))
    documented = (bits(ch[tied], len(weight)) @ weight).sum(axis=1)
    keys = {"least_cost": (-spend,), "spend": (spend,), "least_documented": (documented,),
            "spend_then_documented": (spend, documented)}[rule]
    keep = np.arange(len(tied))
    for key in keys:
        keep = keep[key[keep] >= key[keep].max() - TOL]
    return tied[keep]


def myopic_range(ins, overhead):
    """Every schedule a full-graph myopic planner could return through its wave ties."""
    x, c, r, within = tables(ins, overhead)
    idx, release = np.arange(len(x)), np.array(ins["release"])
    worst = r.max(axis=1)
    frontier = [(0,)]
    for t, budget in enumerate(ins["budgets"]):
        ok = within & ~np.any(x & (release > t), axis=1)
        cache, out = {}, []
        for seq in frontier:
            prev = seq[-1]
            if prev not in cache:
                s = idx[ok & ((idx & prev) == prev) & (c - c[prev] <= budget)]
                cache[prev] = s[worst[s] <= worst[s].min() + TOL]
            out += [seq + (int(m),) for m in cache[prev]]
        frontier = out
    plans = np.array(frontier)[:, 1:]
    base = float(r[0].max())
    return 100 * (base - ((r[plans[:, 0]] + r[plans[:, 1]] + r[plans[:, 2]]) / 3).max(axis=1)) / base


def myopic_least_cost(ins, overhead):
    """Each wave: least worst-scenario exposure, then least cost, then smallest mask."""
    x, c, r, within = tables(ins, overhead)
    idx, release = np.arange(len(x)), np.array(ins["release"])
    worst, prev, plan = r.max(axis=1), 0, []
    for t, budget in enumerate(ins["budgets"]):
        s = idx[within & ~np.any(x & (release > t), axis=1) & ((idx & prev) == prev) & (c - c[prev] <= budget)]
        s = s[worst[s] <= worst[s].min() + TOL]
        prev = int(s[np.lexsort((s, c[s]))[0]])
        plan.append(prev)
    base = float(r[0].max())
    return float(100 * (base - (sum(r[m] for m in plan) / 3).max()) / base)


def myopic_spend(ins, overhead):
    """One-wave planner that breaks each wave's ties by the largest spend."""
    x, c, r, within = tables(ins, overhead)
    idx, release = np.arange(len(x)), np.array(ins["release"])
    worst, frontier = r.max(axis=1), [(0,)]
    for t, budget in enumerate(ins["budgets"]):
        ok = within & ~np.any(x & (release > t), axis=1)
        out = []
        for seq in frontier:
            prev = seq[-1]
            s = idx[ok & ((idx & prev) == prev) & (c - c[prev] <= budget)]
            s = s[worst[s] <= worst[s].min() + TOL]
            out += [seq + (int(m),) for m in s[c[s] >= c[s].max()]]
        frontier = out
    plans = np.array(frontier)[:, 1:]
    base = float(r[0].max())
    red = 100 * (base - ((r[plans[:, 0]] + r[plans[:, 1]] + r[plans[:, 2]]) / 3).max(axis=1)) / base
    return {"mean": float(red.mean()), "worst": float(red.min())}


def proposition_stats(ins, overhead, ch, tied):
    """How often the sufficient condition explains a best/worst tie, and the bound."""
    red = true_reduction(ins, overhead, ch[tied])
    key = np.round(red, 6)  # equal outcomes: first in enumeration order, on every platform
    a, b = ch[tied][int(np.argmax(key))], ch[tied][int(np.argmin(key))]
    if red.max() - red.min() <= 1e-6:
        return None
    n = len(ins["assets"])
    xa, xb = bits(a, n).astype(bool), bits(b, n).astype(bool)
    holds = True
    for t in range(3):
        differ = set(np.flatnonzero(xa[t] != xb[t]).tolist())
        for members, _ in bundles(ins, True):
            if differ & set(members) and not any(k not in differ and not xa[t, k] for k in members):
                holds = False
    total = sum((w for t in range(3) for members, w in bundles(ins)
                 if xa[t, members].all() != xb[t, members].all()), np.zeros(len(SCENARIOS)))
    r = tables(ins, overhead)[2]
    base = float(r[0].max())
    bound = 100 * float(total.max()) / 3 / base
    return {"holds": bool(holds), "gap": float(red.max() - red.min()), "bound": bound}


def audit(ins, assets):
    """Record every true dependency of the listed assets."""
    chosen = set(int(a) for a in assets)
    flows = [{**f, "static_assets": sorted(set(f["static_assets"]) | (chosen & set(f["assets"])))} for f in ins["flows"]]
    return {**ins, "flows": flows}


def analyse(ins, overhead, draws=20, seed=0):
    ch, cost = chains(ins, overhead)
    red = true_reduction(ins, overhead, ch)
    full = float(red.max())
    tied = tied_set(ins, overhead, ch)
    n = len(ins["assets"])
    out = {"full": full, "best_tie": float(red[tied].max()), "worst_tie": float(red[tied].min()), "rules": {}}
    for rule in RULES:
        m = rule_members(ins, ch, cost, tied, rule)
        out["rules"][rule] = {"mean": float(red[m].mean()), "worst": float(red[m].min()), "members": int(len(m))}
    mr = myopic_range(ins, overhead)
    out["myopic_best"], out["myopic_worst"] = float(mr.max()), float(mr.min())
    out["myopic_least_cost"] = myopic_least_cost(ins, overhead)

    out["myopic_spend"] = myopic_spend(ins, overhead)
    out["proposition"] = proposition_stats(ins, overhead, ch, tied)
    member = bits(ch[tied], n)
    flips = np.flatnonzero((member.max(axis=0) != member.min(axis=0)).any(axis=0))
    hidden = sorted({i for f in ins["flows"] for i in set(f["assets"]) - set(f["static_assets"])})
    invisible = np.flatnonzero(recorded_consumers(ins) == 0)
    out.update(flips=[int(i) for i in flips], hidden=[int(i) for i in hidden],
               invisible=[int(i) for i in invisible],
               invisible_and_flipping=int(len(set(invisible) & set(flips))))

    def after(assets):
        seen = audit(ins, assets)
        t = tied_set(seen, overhead, ch)
        m = rule_members(seen, ch, cost, t, "least_documented")
        return float(red[t].min()), float(red[t].max()), float(red[m].mean())

    rng = np.random.default_rng(70000 + seed)
    random = [after(rng.choice(n, size=len(flips), replace=False)) for _ in range(draws)]
    out["audit_flips"] = dict(zip(("worst", "best", "rule"), after(flips)))
    out["audit_random"] = dict(zip(("worst", "best", "rule"), np.mean(random, axis=0).tolist()))

    # Harvest-now-decrypt-later variant: confidentiality exposure accumulates over
    # waves, forgery exposure depends on the state when the plan ends.
    def split(observed):
        x = bits(np.arange(2 ** n), n).astype(bool)
        parts = {"kem": np.zeros((2 ** n, 3)), "sig": np.zeros((2 ** n, 3))}
        for members, w in bundles(ins, observed):
            parts[ins["assets"][members[0]]["kind"]] += (~np.all(x[:, members], axis=1))[:, None] * w
        return parts

    def score(p):
        k = (p["kem"][ch[:, 0]] + p["kem"][ch[:, 1]] + p["kem"][ch[:, 2]]) / 3
        return (k + p["sig"][ch[:, 2]]).max(axis=1)

    truth, seen = split(False), split(True)
    base = float((truth["kem"][0] + truth["sig"][0]).max())
    h_true = 100 * (base - score(truth)) / base
    part = score(seen)
    ht = np.flatnonzero(part <= part.min() + TOL)
    m = rule_members(ins, ch, cost, ht, "least_documented")
    out["hndl"] = {"full": float(h_true.max()), "best_tie": float(h_true[ht].max()),
                   "worst_tie": float(h_true[ht].min()), "rule": float(h_true[m].mean())}
    return out
