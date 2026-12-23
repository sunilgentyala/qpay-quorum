"""Run paired synthetic experiments and actual local PQC primitive benchmarks."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from .crypto_bench import benchmark, overhead
from .bom import inventories
from .evidence import admission, digest, claim, new_keys, attest, authorized, Attestation
from .model import make_instance, build_tables, optimal, greedy, evaluate, feasible


def write_json(path,value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True,allow_nan=False)+"\n")


def adversarial():
    keys=new_keys()
    trust={r:k.public_key() for r,k in keys.items()}
    c=claim("asset-a","snapshot-a","epoch-1")
    pair=[attest(r,k,c) for r,k in keys.items()]
    bad=Attestation(pair[1].role,pair[1].signature[:-1]+bytes([pair[1].signature[-1]^1]))
    fake=new_keys()
    cases=[
        ("valid",c,pair,trust,"asset-a","snapshot-a","epoch-1",True),
        ("missing-role",c,pair[:1],trust,"asset-a","snapshot-a","epoch-1",False),
        ("duplicate-role",c,[pair[0],pair[0]],trust,"asset-a","snapshot-a","epoch-1",False),
        ("tampered-signature",c,[pair[0],bad],trust,"asset-a","snapshot-a","epoch-1",False),
        ("cross-asset",c,pair,trust,"asset-b","snapshot-a","epoch-1",False),
        ("stale-snapshot",c,pair,trust,"asset-a","snapshot-b","epoch-1",False),
        ("stale-epoch",c,pair,trust,"asset-a","snapshot-a","epoch-2",False),
        ("modified-claim",{**c,"ready":False},pair,trust,"asset-a","snapshot-a","epoch-1",False),
        ("untrusted-signer",c,[pair[0],attest("verification",fake["verification"],c)],trust,"asset-a","snapshot-a","epoch-1",False),
        ("disagreement",c,[pair[0],attest("verification",keys["verification"],{**c,"ready":False})],trust,"asset-a","snapshot-a","epoch-1",False),
        ("same-key-roles",c,[pair[0],attest("verification",keys["inventory"],c)],{"inventory":trust["inventory"],"verification":trust["inventory"]},"asset-a","snapshot-a","epoch-1",False),
    ]
    out=[]
    for name,value,proof,t,a,s,e,expected in cases:
        actual=authorized(value,proof,t,asset=a,snapshot=s,epoch=e)
        out.append({"case":name,"expected":expected,"authorized":actual,"pass":actual==expected})
    assert all(r["pass"] for r in out)
    return out


def bootstrap_ci(values, seed=9901, n=5000):
    rng=np.random.default_rng(seed)
    v=np.array(values,dtype=float)
    means=v[rng.integers(0,len(v),(n,len(v)))].mean(axis=1)
    return [float(np.quantile(means,.025)),float(np.quantile(means,.975))]


def run(out, seeds=40, samples=500, calibration=None):
    out.mkdir(parents=True,exist_ok=True)
    bench=benchmark(samples) if calibration is None else json.loads(Path(calibration).read_text())
    write_json(out/"crypto_benchmark.json",bench)
    delta=overhead(bench)
    write_json(out/"overhead.json",delta)
    rows=[]; sensitivity=[]; examples=out/"inventory_examples";examples.mkdir(exist_ok=True)
    keys=new_keys()
    for seed in range(seeds):
        instance=make_instance(seed)
        ai,pqc=inventories(instance)
        gate=admission(instance["assets"],digest(pqc),f"experiment-seed-{seed}",keys)
        assert gate==[a["ready"] for a in instance["assets"]]
        if seed==0:
            write_json(examples/"aibom.json",ai);write_json(examples/"pqcbom.json",pqc)
            write_json(examples/"admission.json",{a["id"]:eligible for a,eligible in zip(instance["assets"],gate)})
        truth=build_tables(instance,delta)
        static=build_tables(instance,delta,observed=True)
        for fraction in (.35,.55,.75):
            budget=int(sum(a["cost"] for a in instance["assets"])*fraction)
            indices={"no_migration":0, "static_exact":optimal(static,budget,gate),
                     "joint_greedy":greedy(truth,budget,gate),"joint_exact":optimal(truth,budget,gate),
                     "oracle_no_gate":optimal(truth,budget,[True]*len(gate))}
            assert all(feasible(truth,budget,gate)[indices[k]] for k in indices if k!="oracle_no_gate")
            for method, idx in indices.items():
                v=evaluate(truth,idx)
                selected=truth[0][idx]
                v["unverified_upgrades"]=sum(bool(on and not eligible) for on,eligible in zip(selected,gate))
                rows.append({"seed":seed,"budget_fraction":fraction,"budget":budget,"method":method,**v})
        for headroom_scale in (.5, 1., 2.):
            scaled={**instance,"flows":[{**f,"headroom_us":f["headroom_us"]*headroom_scale,
                                       "headroom_bytes":f["headroom_bytes"]*headroom_scale}
                                      for f in instance["flows"]]}
            table=build_tables(scaled,delta)
            budget=int(sum(a["cost"] for a in instance["assets"])*.55)
            ix=optimal(table,budget,gate)
            sensitivity.append({"seed":seed,"scale":headroom_scale,**evaluate(table,ix)})
    write_json(out/"sensitivity.json",sensitivity)
    write_json(out/"scenarios.json",rows)
    flat=[{**r,"risk_by_scenario":json.dumps(r["risk_by_scenario"])} for r in rows]
    with (out/"scenarios.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=flat[0].keys());w.writeheader();w.writerows(flat)
    summary=[]
    for fraction in (.35,.55,.75):
        baseline={r["seed"]:r["risk_reduction_pct"] for r in rows if r["budget_fraction"]==fraction and r["method"]=="joint_exact"}
        for method in indices:
            selected=[r for r in rows if r["budget_fraction"]==fraction and r["method"]==method]
            reductions=[r["risk_reduction_pct"] for r in selected]
            diffs=[baseline[r["seed"]]-r["risk_reduction_pct"] for r in selected]
            summary.append({"budget_fraction":fraction,"method":method,"n":len(selected),
                            "mean_reduction_pct":float(np.mean(reductions)),"reduction_ci95":bootstrap_ci(reductions),
                            "joint_minus_method_pp":float(np.mean(diffs)),"paired_delta_ci95":bootstrap_ci(diffs),
                            "mean_cost":float(np.mean([r["cost"] for r in selected])),
                            "unverified_upgrades":sum(r["unverified_upgrades"] for r in selected),
                            "feasible_headroom":sum(r["headroom_ok"] for r in selected)})
    write_json(out/"summary.json",summary)
    write_json(out/"adversarial.json",adversarial())
    print(f"Completed {seeds} paired instances, {len(rows)} strategy-budget rows; 11 evidence checks.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("results"))
    parser.add_argument("--seeds",type=int,default=40)
    parser.add_argument("--samples",type=int,default=500)
    parser.add_argument("--calibration",type=Path,help="Reuse an immutable benchmark JSON to reproduce allocation results")
    args=parser.parse_args()
    if not 2<=args.seeds<=1000:
        parser.error("seeds must be 2..1000")
    run(args.out,args.seeds,args.samples,args.calibration)


if __name__=="__main__":
    main()
