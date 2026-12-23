"""Three deterministic evidence roles; analytic/simulated reliability, not LLM outcomes."""
from dataclasses import dataclass
from math import comb
import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa
from .evidence import canonical

ROLES=("inventory","runtime","verification")
DOMAIN=b"qpay-quorum/three-role/v2\x00"

@dataclass(frozen=True)
class Proof:
    role: str
    signature: bytes

def keys():
    return {r:mldsa.MLDSA65PrivateKey.generate() for r in ROLES}

def claim(asset,snapshot,epoch):
    return {"asset":asset,"snapshot":snapshot,"epoch":epoch,"ready":True,"schema":"qpay-quorum-v2"}

def sign(role,key,value):
    return Proof(role,key.sign(DOMAIN+role.encode()+b"\x00"+canonical(value)))

def verify(value,proofs,pinned,asset,snapshot,epoch,threshold=2):
    if not 1<=threshold<=3 or value!=claim(asset,snapshot,epoch) or value.get("ready") is not True:return False
    if set(pinned)!=set(ROLES) or len({p.public_bytes_raw() for p in pinned.values()})!=3:return False
    rs=[p.role for p in proofs]
    if len(set(rs))!=len(rs) or len(rs)<threshold or any(r not in pinned for r in rs):return False
    try:
        for p in proofs:pinned[p.role].verify(p.signature,DOMAIN+p.role.encode()+b"\x00"+canonical(value))
    except (InvalidSignature,ValueError,TypeError):return False
    return True

def tail(p,k,n=3):
    return sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))

def rates(false_positive,sensitivity,common,k):
    """Mixture: common failure means all unready vote yes / all ready vote no."""
    return {"false_admission":common+(1-common)*tail(false_positive,k),
            "true_admission":(1-common)*tail(sensitivity,k)}

def experiment(n=100000,seed=7721):
    rng=np.random.default_rng(seed);out=[]
    for common in (0.,.01,.05,.10):
        fail=rng.random(n)<common
        bad=rng.random((n,3))<.08;bad[fail]=True
        good=rng.random((n,3))<.92;good[fail]=False
        for k in (1,2,3):
            calc=rates(.08,.92,common,k)
            observed={"false_admission":float(np.mean(bad.sum(axis=1)>=k)),
                      "true_admission":float(np.mean(good.sum(axis=1)>=k))}
            # Six standard errors plus a small discrete tolerance.
            assert all(abs(observed[a]-calc[a])<=6*np.sqrt(calc[a]*(1-calc[a])/n)+1/n for a in calc)
            out.append({"common_failure":common,"threshold":k,"trials_per_class":n,
                        "analytic":calc,"simulated":observed})
    return out

def checks():
    ks=keys();p={r:k.public_key() for r,k in ks.items()};c=claim("asset","snapshot","epoch")
    sigs=[sign(r,k,c) for r,k in ks.items()]
    fake=keys();wrong=sign("runtime",fake["runtime"],c)
    corrupt=Proof("runtime",sigs[1].signature[:-1]+bytes([sigs[1].signature[-1]^1]))
    cases=[("two valid",c,sigs[:2],p,"snapshot","epoch",2,True),
           ("three valid",c,sigs,p,"snapshot","epoch",3,True),
           ("one insufficient",c,sigs[:1],p,"snapshot","epoch",2,False),
           ("duplicate role",c,[sigs[0],sigs[0]],p,"snapshot","epoch",2,False),
           ("corrupt signature",c,[sigs[0],corrupt],p,"snapshot","epoch",2,False),
           ("untrusted signer",c,[sigs[0],wrong],p,"snapshot","epoch",2,False),
           ("stale snapshot",c,sigs,p,"new","epoch",2,False),
           ("stale epoch",c,sigs,p,"snapshot","new",2,False),
           ("negative assertion",{**c,"ready":False},sigs,p,"snapshot","epoch",2,False),
           ("two insufficient for all",c,sigs[:2],p,"snapshot","epoch",3,False),
           ("same pinned keys",c,sigs,{r:p["inventory"] for r in ROLES},"snapshot","epoch",2,False)]
    out=[]
    for name,value,proofs,pins,snapshot,epoch,k,expected in cases:
        actual=verify(value,proofs,pins,"asset",snapshot,epoch,k)
        assert actual==expected
        out.append({"case":name,"expected":expected,"observed":actual,"pass":True})
    return out
