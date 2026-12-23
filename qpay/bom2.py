"""V2 local research inventories and an independently verifiable signed example.
Not a CycloneDX or SPDX conformance claim; no operational scan or key export.
"""
import base64,hashlib,json
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import mldsa
from .evidence import digest
from .quorum3 import ROLES,keys,claim,sign,verify,Proof
from .staged import instance

def build(seed=0):
    ins=instance(seed);here=Path(__file__).parent
    roles={"inventory":"bom2.py","runtime":"workflow.py","verification":"quorum3.py",
           "planner":"staged.py","evaluation":"extended.py"}
    ai={"schema":"qpay-aibom-v2","scope":"synthetic offline","agents":[
        {"id":r,"kind":"deterministic","model":None,"code_file":f,
         "sha256":hashlib.sha256((here/f).read_bytes()).hexdigest(),
         "permissions":["read_synthetic_inputs","propose_or_verify"],
         "deployment_privilege":False} for r,f in roles.items()],
        "role_links":[{"from":"inventory","to":"verification"},{"from":"runtime","to":"verification"},
                      {"from":"verification","to":"planner"},{"from":"planner","to":"evaluation"}]}
    pq={"schema":"qpay-pqcbom-v2","scope":"synthetic offline","aibom_sha256":digest(ai),
        "seed":seed,"budgets":ins["budgets"],
        "assets":[{**a,"current":"X25519" if a["kind"]=="kem" else "Ed25519",
                   "proposed":"ML-KEM-768" if a["kind"]=="kem" else "ML-DSA-65",
                   "release_wave":ins["release"][i],
                   "evidence_source":"generated not observed"} for i,a in enumerate(ins["assets"])],
        "flows":[{**f,"assets":[ins["assets"][i]["id"] for i in f["assets"]],
                    "static_assets":[ins["assets"][i]["id"] for i in f["static_assets"]]} for f in ins["flows"]]}
    return ai,pq

def validate(ai,pq):
    if ai.get("schema")!="qpay-aibom-v2" or pq.get("schema")!="qpay-pqcbom-v2" or pq.get("aibom_sha256")!=digest(ai):
        return False
    agents=ai.get("agents",[]);assets=pq.get("assets",[])
    roles=[a.get("id") for a in agents];assetids=[a.get("id") for a in assets]
    if set(roles)!={"inventory","runtime","verification","planner","evaluation"} or len(roles)!=5:return False
    if not assetids or len(set(assetids))!=len(assetids):return False
    if any(a.get("deployment_privilege") is not False or a.get("model") is not None for a in agents):return False
    for f in pq.get("flows",[]):
        if not set(f["static_assets"])<=set(f["assets"])<=set(assetids):return False
    return True

def make_evidence(pq):
    asset=next(a for a in pq["assets"] if a["release_wave"]==0)["id"]
    d=digest(pq);epoch="synthetic-wave-0";keys_=keys()
    m=claim(asset,d,epoch)
    proofs=[sign(role,keys_[role],m) for role in ROLES[:2]]
    return {"claim":m,"threshold":2,"pinned_public_keys":{r:base64.b64encode(k.public_key().public_bytes_raw()).decode() for r,k in keys_.items()},
            "proofs":[{"role":p.role,"signature":base64.b64encode(p.signature).decode()} for p in proofs],
            "notice":"Synthetic self-issued example; public keys are supplied inside this demo and are not an external trust root."}

def verify_example(ai,pq,evidence,expected_keys):
    """Caller must supply independently pinned keys. Demo pins equal exported public keys."""
    if not validate(ai,pq):return False
    v=evidence["claim"];asset=v["asset"];epoch="synthetic-wave-0"
    if not any(a["id"]==asset and a["release_wave"]==0 for a in pq["assets"]):return False
    proofs=[Proof(p["role"],base64.b64decode(p["signature"],validate=True)) for p in evidence["proofs"]]
    return verify(v,proofs,expected_keys,asset,digest(pq),epoch,2)

def read_keys(evidence):
    return {r:mldsa.MLDSA65PublicKey.from_public_bytes(base64.b64decode(b,validate=True)) for r,b in evidence["pinned_public_keys"].items()}

def generate(out):
    out.mkdir(parents=True,exist_ok=True);ai,pq=build();e=make_evidence(pq)
    assert verify_example(ai,pq,e,read_keys(e))
    for name,v in [("aibom_v2.json",ai),("pqcbom_v2.json",pq),("signed_example.json",e)]:
        (out/name).write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("results/v2/inventories"))
    args=p.parse_args();generate(args.out);print("Signed cross-linked inventory example: PASS")
