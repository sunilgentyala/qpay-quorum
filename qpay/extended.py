"""Run v2 experiments without changing immutable v1 reference."""
import argparse
import json
from pathlib import Path
import numpy as np
from .staged import instance,solve,myopic,evaluate
from .quorum3 import experiment,checks
from .workflow import benchmark,summarize
from .experiment import bootstrap_ci

def write(p,v):
    p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")

def run(out,calibration,seeds,n,repeats,nvotes):
    out.mkdir(parents=True,exist_ok=True);o=json.loads(calibration.read_text())
    raw=[]
    for seed in range(seeds):
        ins=instance(seed)
        plans={"joint_lookahead":solve(ins,o),"joint_myopic":myopic(ins,o),"partial_lookahead":solve(ins,o,True)}
        vals={m:evaluate(ins,o,p) for m,p in plans.items()}
        assert vals["joint_lookahead"]["mean_exposure"]<=min(vals["joint_myopic"]["mean_exposure"],vals["partial_lookahead"]["mean_exposure"])+1e-6
        raw.extend({"seed":seed,"method":m,**v} for m,v in vals.items())
    summary=[]
    base={r["seed"]:r["reduction_pct"] for r in raw if r["method"]=="joint_lookahead"}
    for m in plans:
        sel=[r for r in raw if r["method"]==m]
        r=[v["reduction_pct"] for v in sel];diff=[base[v["seed"]]-v["reduction_pct"] for v in sel]
        summary.append({"method":m,"n":len(r),"mean_reduction_pct":float(np.mean(r)),
                        "ci95":bootstrap_ci(r),"paired_delta_pp":float(np.mean(diff)),
                        "paired_ci95":bootstrap_ci(diff),"mean_terminal_reduction_pct":float(np.mean([v["terminal_reduction_pct"] for v in sel]))})
    write(out/"staged_raw.json",raw);write(out/"staged_summary.json",summary)
    votes=experiment(nvotes);write(out/"quorum_reliability.json",votes);write(out/"quorum_checks.json",checks())
    b=benchmark(n,repeats);ss,queue=summarize(b)
    write(out/"workflow_raw.json",b);write(out/"workflow_summary.json",ss);write(out/"queue.json",queue)
    print(f"PASS {seeds} networks / {len(raw)} schedules; {len(votes)} vote configurations; {b['total_records']} actual record operations; {len(queue)} queue simulations.")
    return summary,ss
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("results/v2"))
    p.add_argument("--calibration",type=Path,default=Path("results/overhead.json"))
    p.add_argument("--seeds",type=int,default=36);p.add_argument("--records",type=int,default=300)
    p.add_argument("--replicates",type=int,default=3);p.add_argument("--votes",type=int,default=100000)
    a=p.parse_args();run(a.out,a.calibration,a.seeds,a.records,a.replicates,a.votes)
