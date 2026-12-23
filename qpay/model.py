"""Finite scenario optimization with explicitly synthetic payment-path graph."""
import math
import numpy as np

NAMES = ("api-transport", "gateway-signing", "fraud-agent-link", "fraud-agent-attestation",
         "routing-transport", "routing-signature", "clearing-transport", "clearing-signature",
         "settlement-signature", "archive-key-wrap", "reconciliation-signature", "audit-attestation")
KINDS = ("kem","sig","kem","sig","kem","sig","kem","sig","sig","kem","sig","sig")
FLOW_NAMES = ("retail-transfer","instant-payment","cross-border","settlement",
              "fraud-review","reconciliation","audit-export","archive-read")
PATHS = ((0,1,2,3,4,5),(0,1,4,5,6,7),(0,1,6,7,8),(6,7,8),(2,3,11),
         (4,5,9,10),(3,9,11),(0,9,10))
MEANS = (8.,15.,30.)  # hypothetical years to cryptographically relevant quantum capability
WIRE_MBPS = 100.  # illustrative link capacity for serialization proxy


def make_instance(seed):
    rng = np.random.default_rng(seed)
    assets = [{"id": name, "kind": kind, "cost": int(rng.integers(1,7)),
               "ready": bool(rng.random() >= .12),
               "owner": "ai-platform" if i in (2,3,11) else "payment-platform"}
              for i,(name,kind) in enumerate(zip(NAMES,KINDS))]
    flows = []
    for j,(name,path) in enumerate(zip(FLOW_NAMES, PATHS)):
        # Static inventory misses selected AI/runtime and archive dependencies.
        observed = [i for i in path if i not in (2,3,9,11) or rng.random() >= .55]
        flows.append({"id": name, "assets": list(path), "static_assets": observed,
                      "conf_years": int(rng.integers(2,16)), "auth_years": int(rng.integers(1,6)),
                      "conf_impact": int(rng.integers(1,11)), "auth_impact": int(rng.integers(1,11)),
                      "headroom_us": float(rng.choice([1000.,3000.,8000.,15000.])),
                      "headroom_bytes": int(rng.choice([4000,7000,12000,18000]))})
    return {"seed":seed,"assets":assets,"flows":flows}


def quantum_cdf(horizon, mean):
    if horizon < 0 or mean <= 0:
        raise ValueError("invalid horizon/mean")
    return -math.expm1(-horizon/mean)


def masks(n):
    if not 0 <= n <= 20:
        raise ValueError("exact solver restricted to at most twenty assets")
    return ((np.arange(2**n, dtype=np.uint64)[:,None] >>
             np.arange(n, dtype=np.uint64)[None,:]) & 1).astype(bool)


def build_tables(instance, overhead, observed=False):
    a, f = instance["assets"], instance["flows"]
    x = masks(len(a))
    costs = x @ np.array([z["cost"] for z in a])
    latency = np.zeros((len(x),len(f)))
    bytes_ = np.zeros_like(latency)
    risks = np.zeros((len(x),len(MEANS)))
    for j, flow in enumerate(f):
        full = flow["assets"]
        path = flow["static_assets"] if observed else full
        for i in full:  # conservative: enforce declared physical headroom using full path
            us,b = overhead[a[i]["kind"]]
            bytes_[:,j] += x[:,i]*b
            latency[:,j] += x[:,i]*(us+8*b/WIRE_MBPS)
        for kind,h,w in (("kem",flow["conf_years"],flow["conf_impact"]),
                         ("sig",flow["auth_years"],flow["auth_impact"])):
            ids = [i for i in path if a[i]["kind"]==kind]
            if ids:
                exposed = ~np.all(x[:,ids],axis=1)
                risks += exposed[:,None] * np.array([w*quantum_cdf(h,m) for m in MEANS])
    within = np.all(latency <= np.array([z["headroom_us"] for z in f])+1e-9,axis=1)
    within &= np.all(bytes_ <= np.array([z["headroom_bytes"] for z in f])+1e-9,axis=1)
    return x,costs,risks,within,latency,bytes_


def feasible(table,budget,admitted):
    x,costs,risk,within,_,_ = table
    return (costs<=budget)&within&~np.any(x & ~np.array(admitted,dtype=bool),axis=1)


def optimal(table,budget,admitted):
    allowed = np.flatnonzero(feasible(table,budget,admitted))
    _,cost,risk,_,_,_=table
    # Minimize worst scenario risk, then migration cost, then mask as deterministic tie break.
    return int(min(allowed,key=lambda i:(round(float(max(risk[i])),12),int(cost[i]),int(i))))


def greedy(table,budget,admitted):
    x,cost,risk,_,_,_=table
    permitted=feasible(table,budget,admitted)
    score=np.max(risk,axis=1)
    current=0
    while True:
        candidates=[current | (1<<i) for i in range(x.shape[1]) if not x[current,i]]
        candidates=[i for i in candidates if permitted[i] and score[i] < score[current]-1e-12]
        if not candidates:
            return current
        current=min(candidates,key=lambda i:(-(score[current]-score[i])/(cost[i]-cost[current]),int(i)))


def evaluate(table, index):
    x,cost,risk,within,lat,bytes_=table
    base=float(max(risk[0]))
    return {"mask":int(index),"upgrades":int(x[index].sum()),"cost":int(cost[index]),
            "worst_residual":float(max(risk[index])),
            "risk_reduction_pct":100*(base-float(max(risk[index])))/base if base else 0.,
            "risk_by_scenario":[float(v) for v in risk[index]],
            "max_path_extra_us":float(max(lat[index])),"max_path_extra_bytes":float(max(bytes_[index])),
            "headroom_ok":bool(within[index])}
