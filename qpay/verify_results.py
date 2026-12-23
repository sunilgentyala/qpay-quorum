"""Independent optimization and reference-result checks; run after full experiment."""
import argparse
import json
from pathlib import Path
from .model import make_instance,build_tables,optimal,evaluate,feasible
from .milp import solve

def verify(results):
    delta=json.loads((results/"overhead.json").read_text())
    rows=json.loads((results/"scenarios.json").read_text())
    selected=[r for r in rows if r["method"]=="joint_exact"]
    max_error=0.
    for r in selected:
        ins=make_instance(r["seed"])
        gate=[a["ready"] for a in ins["assets"]]
        table=build_tables(ins,delta)
        m=solve(ins,delta,r["budget"],gate)
        assert feasible(table,r["budget"],gate)[m["mask"]]
        exact=evaluate(table,optimal(table,r["budget"],gate))["worst_residual"]
        actual=evaluate(table,m["mask"])["worst_residual"]
        error=max(abs(exact-actual),abs(exact-m["worst_residual"]),abs(exact-r["worst_residual"]))
        max_error=max(error,max_error)
        assert error<1e-6, (r,m,error)
    return {"instances":len(selected),"maximum_absolute_objective_error":max_error,"tolerance":1e-6,"status":"PASS"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--results",type=Path,default=Path("results"));a=p.parse_args()
    r=verify(a.results);print(json.dumps(r,indent=2));(a.results/"milp_verification.json").write_text(json.dumps(r,indent=2)+"\n")
