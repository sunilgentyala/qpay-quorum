"""Networks that are not copies of the reference block.

Every family draws flows from scratch, lets any asset be missed by the inventory
and varies the chance of being missed by asset.
"""
import numpy as np

FAMILIES = ("heavy_tail", "shared_root", "tiered")
EXTRA = ("degree_hidden",)  # added after review; see docs/CONFIRMATORY_PLAN.md


def network(family, seed, assets=12):
    if family not in FAMILIES + EXTRA:
        raise ValueError("unknown family")
    rng = np.random.default_rng([(FAMILIES + EXTRA).index(family), assets, seed])
    n, nflows = assets, 2 * assets // 3
    kinds = ["kem" if i % 2 == 0 else "sig" for i in range(n)]
    costs = rng.integers(1, 7, n)
    flows_members, miss = [], np.zeros(n)
    if family == "degree_hidden":
        p = 1.0 / np.arange(1, n + 1) ** 1.2
        p = rng.permutation(p / p.sum())
        for _ in range(nflows):
            flows_members.append(sorted(int(i) for i in rng.choice(n, size=int(rng.integers(3, 7)), replace=False, p=p)))
        degree = np.array([sum(i in m for m in flows_members) for i in range(n)])
        miss = 0.05 + 0.55 * degree / degree.max()
    elif family == "heavy_tail":
        # Popularity falls off as a power law; a third of assets are poorly recorded.
        p = 1.0 / np.arange(1, n + 1) ** 1.2
        p = rng.permutation(p / p.sum())
        miss = np.where(rng.random(n) < 1 / 3, 0.6, 0.05)
        for _ in range(nflows):
            flows_members.append(sorted(int(i) for i in rng.choice(n, size=int(rng.integers(3, 7)), replace=False, p=p)))
    elif family == "shared_root":
        # One signing root (asset 1) on every flow and often not recorded on it.
        miss = np.full(n, 0.1)
        miss[1] = 0.5
        others = [i for i in range(n) if i != 1]
        for _ in range(nflows):
            flows_members.append(sorted([1] + [int(i) for i in rng.choice(others, size=int(rng.integers(2, 5)), replace=False)]))
    else:
        # Three tiers; a flow takes one or two assets per tier. Deeper tiers are
        # recorded less well.
        tiers = np.array_split(rng.permutation(n), 3)
        for tier, rate in zip(tiers, (0.05, 0.25, 0.6)):
            miss[tier] = rate
        for _ in range(nflows):
            members = []
            for tier in tiers:
                members += [int(i) for i in rng.choice(tier, size=int(rng.integers(1, 3)), replace=False)]
            flows_members.append(sorted(members))
    flows = []
    for j, members in enumerate(flows_members):
        flows.append({"id": f"flow-{j}", "assets": members,
                      "static_assets": [i for i in members if rng.random() >= miss[i]],
                      "conf_years": int(rng.integers(2, 16)), "auth_years": int(rng.integers(1, 6)),
                      "conf_impact": int(rng.integers(1, 11)), "auth_impact": int(rng.integers(1, 11)),
                      "headroom_us": 2 * float(rng.choice([1000., 3000., 8000., 15000.])),
                      "headroom_bytes": 2 * int(rng.choice([4000, 7000, 12000, 18000]))})
    total = int(costs.sum())
    return {"seed": seed, "family": family,
            "assets": [{"id": f"a{i}", "kind": kinds[i], "cost": int(costs[i])} for i in range(n)],
            "flows": flows, "release": [int(v) for v in rng.choice([0, 1, 2, 3], size=n, p=[.57, .23, .12, .08])],
            "budgets": [int(total * q) for q in (.20, .20, .25)]}
