"""Re-evaluate archived schedules, analytical quorum values and raw timing summaries."""
import argparse,json
from pathlib import Path
import numpy as np
from .staged import instance,evaluate
from .quorum3 import experiment
from .workflow import summarize
from .experiment import bootstrap_ci
def verify(results,calibration):
    load=lambda x:json.loads((results/x).read_text())
    o=json.loads(calibration.read_text());raw=load("staged_raw.json")
    for row in raw:
        computed=evaluate(instance(row["seed"]),o,row["masks"])
        for k,v in computed.items():np.testing.assert_allclose(v,row[k],rtol=1e-10,atol=1e-10)
    ref={r["seed"]:r["reduction_pct"] for r in raw if r["method"]=="joint_lookahead"}
    for summary in load("staged_summary.json"):
        selected=[r for r in raw if r["method"]==summary["method"]];v=[r["reduction_pct"] for r in selected];d=[ref[r["seed"]]-r["reduction_pct"] for r in selected]
        for k,x in {"n":len(v),"mean_reduction_pct":np.mean(v),"ci95":bootstrap_ci(v),"paired_delta_pp":np.mean(d),"paired_ci95":bootstrap_ci(d),"mean_terminal_reduction_pct":np.mean([r["terminal_reduction_pct"] for r in selected])}.items():np.testing.assert_allclose(x,summary[k])
    q=load("quorum_reliability.json");assert experiment(q[0]["trials_per_class"])==q
    w=load("workflow_raw.json");summary,queue=summarize(w)
    assert summary==load("workflow_summary.json") and queue==load("queue.json")
    print(f"PASS replay: {len(raw)} schedules and summaries, {len(q)} quorum settings, {w['total_records']} frozen records, {len(queue)} queue simulations.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--results",type=Path,default=Path("results/v2"));p.add_argument("--calibration",type=Path,default=Path("results/overhead.json"));a=p.parse_args();verify(a.results,a.calibration)
