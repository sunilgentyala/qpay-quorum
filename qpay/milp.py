"""Independent MILP implementation of the binary path-closure optimization.
Uses SciPy/HiGHS; suitable for testing larger synthetic instances than enumeration.
"""
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix
from .model import MEANS, WIRE_MBPS, quantum_cdf


def solve(instance, overhead, budget, admitted, observed=False):
    assets,flows=instance["assets"],instance["flows"]
    n=len(assets)
    bundles=[]
    for f in flows:
        path=f["static_assets"] if observed else f["assets"]
        for kind,h,w in (("kem","conf_years","conf_impact"),("sig","auth_years","auth_impact")):
            members=[i for i in path if assets[i]["kind"]==kind]
            if members:
                bundles.append((members,[f[w]*quantum_cdf(f[h],m) for m in MEANS]))
    dim=n+len(bundles)+1
    t=dim-1
    rows=[]; lower=[]; upper=[]
    def add(coeff,lo=-np.inf,hi=np.inf):
        row=np.zeros(dim)
        for k,v in coeff.items():row[k]=v
        rows.append(row);lower.append(lo);upper.append(hi)
    add({i:a["cost"] for i,a in enumerate(assets)},hi=budget)
    for f in flows:
        add({i:overhead[assets[i]["kind"]][0]+8*overhead[assets[i]["kind"]][1]/WIRE_MBPS for i in f["assets"]},hi=f["headroom_us"])
        add({i:overhead[assets[i]["kind"]][1] for i in f["assets"]},hi=f["headroom_bytes"])
    for j,(members,weights) in enumerate(bundles):
        y=n+j
        for i in members:
            add({y:1,i:-1},hi=0)
        add({y:1,**{i:-1 for i in members}},lo=1-len(members))
    for s in range(len(MEANS)):
        add({t:1,**{n+j:w[s] for j,(_,w) in enumerate(bundles)}},lo=sum(w[s] for _,w in bundles))
    objective=np.zeros(dim);objective[t]=1
    integrality=np.ones(dim);integrality[t]=0
    ub=np.ones(dim);ub[:n]=admitted;ub[t]=np.inf
    result=milp(objective,integrality=integrality,bounds=Bounds(np.zeros(dim),ub),
                constraints=LinearConstraint(csr_matrix(rows),lower,upper),
                options={"mip_rel_gap":0.0})
    if not result.success:
        raise RuntimeError(result.message)
    bits=np.rint(result.x[:n]).astype(int)
    return {"selected":bits.tolist(),"worst_residual":float(result.fun),
            "mask":sum(int(b)<<i for i,b in enumerate(bits))}
