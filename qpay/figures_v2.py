"""Render the frozen v2 experiment results; figures do not rerun benchmarks."""
import argparse,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
COLORS=["#136F83","#BF7545","#70629E"]
def main(results,assets):
    assets.mkdir(parents=True,exist_ok=True)
    def load(name):return json.loads((results/name).read_text())
    def save(fig,name):
        fig.tight_layout()
        for ext in ("pdf","png"):fig.savefig(assets/f"{name}.{ext}",dpi=190,bbox_inches="tight")
        plt.close(fig)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,"grid.alpha":.22,"axes.axisbelow":True})
    r=load("staged_summary.json");fig,ax=plt.subplots(figsize=(7.3,3.0))
    y=np.arange(3);v=np.array([x["mean_reduction_pct"] for x in r]);ci=np.array([x["ci95"] for x in r])
    ax.barh(y,v,color=COLORS,xerr=[v-ci[:,0],ci[:,1]-v],capsize=4)
    ax.set_yticks(y,["Full graph, lookahead","Full graph, myopic","Partial graph, lookahead"]);ax.invert_yaxis();ax.set_xlabel("Reduction in worst-scenario average exposure (%)");ax.set_xlim(0,53)
    for i,x in enumerate(v):ax.text(ci[i,1]+.7,i,f"{x:.2f}%",va="center")
    save(fig,"v2_staged")
    r=load("quorum_reliability.json");fig,axs=plt.subplots(1,2,figsize=(7.4,3.1))
    for k,c in zip((1,2,3),COLORS):
        rows=[x for x in r if x["threshold"]==k];x=[100*v["common_failure"] for v in rows]
        for ax,m in zip(axs,("false_admission","true_admission")):
            ax.plot(x,[100*v["analytic"][m] for v in rows],color=c,label=f"{k}-of-3");ax.scatter(x,[100*v["simulated"][m] for v in rows],color=c,s=21)
    axs[0].set_ylabel("False admission (%)");axs[1].set_ylabel("True admission (%)")
    for ax in axs:ax.set_xlabel("Shared failure probability (%)")
    axs[0].legend(frameon=False);save(fig,"v2_quorum")
    r=load("workflow_summary.json");fig,axs=plt.subplots(1,2,figsize=(7.5,3.3))
    for j,(mode,c) in enumerate(zip(("classical","pqc"),COLORS)):
        rows=[x for x in r if x["mode"]==mode];xx=np.arange(3)+(.19 if j else -.19)
        med=np.array([x["median_us"] for x in rows]);tail=np.array([x["p95_us"] for x in rows])
        axs[0].bar(xx,med,.35,color=c,label=mode.upper());axs[0].errorbar(xx,med,yerr=[np.zeros(3),tail-med],fmt="none",ecolor="#25343E",capsize=3)
        axs[1].bar(xx,[x["mean_bytes"] for x in rows],.35,color=c,label=mode.upper())
    axs[0].set_ylabel("Service time (μs), median to p95");axs[0].set_yscale("log");axs[1].set_ylabel("Mean framed bytes per record")
    for ax in axs:ax.set_xticks(range(3),["1","10","100"]);ax.set_xlabel("Records per key exchange");ax.legend(frameon=False)
    save(fig,"v2_workflow")
    r=load("queue.json");fig,axs=plt.subplots(1,2,figsize=(7.4,3.2))
    for mode,c in zip(("classical","pqc"),COLORS):
        rows=[x for x in r if x["batch"]==10 and x["mode"]==mode]
        rates=sorted(set(x["arrival_rate"] for x in rows));rho=[];tail=[]
        for rate in rates:
            sel=[x for x in rows if x["arrival_rate"]==rate];rho.append(sel[0]["utilization"]);tail.append(np.mean([x["p95_sojourn_ms"] for x in sel]) if sel[0]["stable_proxy"] else np.nan)
        axs[0].plot(rates,rho,"o-",color=c,label=mode.upper());axs[1].plot(rates,tail,"o-",color=c,label=mode.upper())
        for rate,p in zip(rates,rho):
            if p>=1:axs[0].plot(rate,p,"x",ms=11,mew=2,color="#A02724")
    axs[0].axhline(1,color="#A02724",ls="--",lw=1,label="Stability boundary");axs[0].set_ylabel("Utilization ρ");axs[1].set_ylabel("Mean of seed-level p95 sojourn (ms)")
    for ax in axs:ax.set_xlabel("Poisson arrival rate (records/s)");ax.legend(frameon=False,fontsize=8)
    save(fig,"v2_queue")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--results",type=Path,default=Path("results/v2"));p.add_argument("--assets",type=Path,default=Path("assets"));a=p.parse_args();main(a.results,a.assets)
