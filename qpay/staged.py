"""Multi-wave, non-ordered threat scenarios. Synthetic decision support only."""
import itertools
import math
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix
from .model import make_instance, quantum_cdf, WIRE_MBPS, masks

# Each pair is a hypothetical mean years for confidentiality/authenticity.
SCENARIOS=((6.,24.),(24.,6.),(12.,12.))
WAVES=3

def instance(seed):
    ins=make_instance(seed)
    rng=np.random.default_rng(60000+seed)
    for f in ins["flows"]:
        # New topology per seed; a randomly selected dependency is added, or removed.
        p=f["assets"]
        if rng.random()<.5:
            candidate=list(set(range(len(ins["assets"])))-set(p))
            if candidate:p.append(int(rng.choice(sorted(candidate))))
        elif len(p)>2:
            p.pop(int(rng.integers(len(p))))
        p.sort()
        f["static_assets"]=[i for i in p if i not in (2,3,9,11) or rng.random()>=.55]
        f["headroom_us"] *= 2
        f["headroom_bytes"] *= 2
    # Release wave is simulated, fixed before planning; 3 means unavailable in study.
    ins["release"]=[int(rng.choice([0,1,2,3],p=[.57,.23,.12,.08])) for _ in ins["assets"]]
    base=sum(a["cost"] for a in ins["assets"])
    ins["budgets"]=[int(base*f) for f in (.20,.20,.25)]
    return ins

def bundles(ins, observed=False):
    ret=[]
    for f in ins["flows"]:
        for k,h,w,idx in (("kem","conf_years","conf_impact",0),("sig","auth_years","auth_impact",1)):
            p=[i for i in f["static_assets" if observed else "assets"] if ins["assets"][i]["kind"]==k]
            if p:ret.append((p,np.array([f[w]*quantum_cdf(f[h],s[idx]) for s in SCENARIOS])))
    return ret

def tables(ins,overhead,observed=False):
    n=len(ins["assets"]);x=masks(n);c=x@np.array([a["cost"] for a in ins["assets"]])
    r=np.zeros((len(x),len(SCENARIOS)))
    for members,w in bundles(ins,observed):
        r+=(~np.all(x[:,members],axis=1))[:,None]*w
    within=np.ones(len(x),dtype=bool)
    for f in ins["flows"]:
        lat=sum(x[:,i]*(overhead[ins["assets"][i]["kind"]][0]+8*overhead[ins["assets"][i]["kind"]][1]/WIRE_MBPS) for i in f["assets"])
        byte=sum(x[:,i]*overhead[ins["assets"][i]["kind"]][1] for i in f["assets"])
        within &= (lat<=f["headroom_us"]+1e-9)&(byte<=f["headroom_bytes"]+1e-9)
    return x,c,r,within

def evaluate(ins,overhead,seq):
    x,c,r,within=tables(ins,overhead)
    prev=0
    assert len(seq)==len(ins["budgets"])
    for t,m in enumerate(seq):
        assert prev&m==prev and within[m] and c[m]-c[prev]<=ins["budgets"][t]
        assert all(not x[m,i] or ins["release"][i]<=t for i in range(x.shape[1]))
        prev=m
    per=np.array([r[m] for m in seq]);base=float(max(r[0]))
    avg=per.mean(axis=0);z=float(max(avg))
    return {"masks":list(map(int,seq)),"mean_exposure":z,"reduction_pct":100*(base-z)/base if base else 0.,
            "terminal_reduction_pct":100*(base-float(max(per[-1])))/base if base else 0.,
            "wave_exposure":per.tolist(),"per_scenario_average":avg.tolist(),
            "wave_costs":[int(c[m]-c[seq[t-1] if t else 0]) for t,m in enumerate(seq)]}

def solve(ins,overhead,observed=False):
    n=len(ins["assets"]);bs=bundles(ins,observed);m=len(bs);T=len(ins["budgets"])
    z=T*(n+m);dim=z+1
    X=lambda t,i:t*(n+m)+i
    Y=lambda t,j:t*(n+m)+n+j
    rows=[];lo=[];hi=[]
    def add(coeff,low=-np.inf,high=np.inf):
        row=np.zeros(dim)
        for i,a in coeff.items():row[i]=a
        rows.append(row);lo.append(low);hi.append(high)
    ub=np.ones(dim);ub[z]=np.inf
    for t in range(T):
        cost={X(t,i):a["cost"] for i,a in enumerate(ins["assets"])}
        for i,a in enumerate(ins["assets"]):
            if t:cost[X(t-1,i)]=-a["cost"];add({X(t,i):1,X(t-1,i):-1},low=0)
            if ins["release"][i]>t:ub[X(t,i)]=0
        add(cost,high=ins["budgets"][t])
        for f in ins["flows"]:
            add({X(t,i):overhead[ins["assets"][i]["kind"]][0]+8*overhead[ins["assets"][i]["kind"]][1]/WIRE_MBPS for i in f["assets"]},high=f["headroom_us"])
            add({X(t,i):overhead[ins["assets"][i]["kind"]][1] for i in f["assets"]},high=f["headroom_bytes"])
        for j,(p,_) in enumerate(bs):
            for i in p:add({Y(t,j):1,X(t,i):-1},high=0)
            add({Y(t,j):1,**{X(t,i):-1 for i in p}},low=1-len(p))
    for s in range(len(SCENARIOS)):
        add({z:1,**{Y(t,j):w[s]/T for t in range(T) for j,(_,w) in enumerate(bs)}},
            low=sum(w[s] for _,w in bs))
    obj=np.zeros(dim);obj[z]=1;integer=np.ones(dim);integer[z]=0
    out=milp(obj,integrality=integer,bounds=Bounds(np.zeros(dim),ub),
             constraints=LinearConstraint(csr_matrix(rows),lo,hi),options={"mip_rel_gap":0.0})
    if not out.success:raise RuntimeError(out.message)
    seq=[sum(int(round(out.x[X(t,i)]))<<i for i in range(n)) for t in range(T)]
    # Verify reported optimal objective by independently computing explicit mask risk.
    _,_,risk,_=tables(ins,overhead,observed)
    assert abs(max(risk[seq].mean(axis=0))-out.fun)<1e-6
    return seq

def myopic(ins,overhead):
    x,c,r,within=tables(ins,overhead);prev=0;seq=[]
    for t,budget in enumerate(ins["budgets"]):
        permitted=within & ((c-c[prev])<=budget) & np.all(x[:,x[prev]],axis=1)
        permitted &= ~np.any(x & (np.array(ins["release"])>t),axis=1)
        prev=int(min(np.flatnonzero(permitted),key=lambda m:(round(float(max(r[m])),12),int(c[m]),int(m))))
        seq.append(prev)
    return seq

def brute_small(ins,overhead):
    """Independent enumeration of each asset's upgrade wave (or never)."""
    assert len(ins["assets"])<=5
    T=len(ins["budgets"]);best=math.inf
    for release in itertools.product(range(T+1),repeat=len(ins["assets"])):
        seq=[sum((1<<i) for i,u in enumerate(release) if u<=t) for t in range(T)]
        try:ev=evaluate(ins,overhead,seq)
        except AssertionError:continue
        best=min(best,ev["mean_exposure"])
    return best
