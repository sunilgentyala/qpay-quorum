"""Publication figures from raw experiment JSON; also a README architecture image."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

COLORS = {"joint_exact":"#007c83","static_exact":"#d98032","joint_greedy":"#5268a0","oracle_no_gate":"#9697a0"}
LABELS = {"joint_exact":"Joint, exact","static_exact":"Static, exact","joint_greedy":"Joint, greedy","oracle_no_gate":"No-gate oracle"}

def save(fig,path):
    fig.savefig(path.with_suffix(".png"),dpi=220,bbox_inches="tight",facecolor="white")
    fig.savefig(path.with_suffix(".pdf"),bbox_inches="tight",facecolor="white")
    plt.close(fig)

def run(results,assets):
    assets.mkdir(parents=True,exist_ok=True)
    data=json.loads((results/"summary.json").read_text())
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,ax=plt.subplots(figsize=(8,4.5),layout="constrained")
    for method in COLORS:
        rows=[r for r in data if r["method"]==method]
        y=np.array([r["mean_reduction_pct"] for r in rows]); ci=np.array([r["reduction_ci95"] for r in rows])
        ax.errorbar([100*r["budget_fraction"] for r in rows],y,yerr=[y-ci[:,0],ci[:,1]-y],
                    capsize=3, marker="o",linewidth=1.8,color=COLORS[method],label=LABELS[method],
                    linestyle="--" if method=="oracle_no_gate" else "-")
    ax.set(xlabel="Migration budget (% of total asset cost)",ylabel="Mean worst-scenario exposure reduction (%)",
           xticks=[35,55,75],ylim=(0,100))
    ax.grid(axis="y",alpha=.2);ax.legend(frameon=False,ncol=2,loc="upper left")
    save(fig,assets/"risk_budget")
    b=json.loads((results/"crypto_benchmark.json").read_text())
    keys=["ed25519_sign","ed25519_verify","mldsa65_sign","mldsa65_verify","x25519_exchange","mlkem768_encapsulate","mlkem768_decapsulate"]
    names=["Ed25519 sign","Ed25519 verify","ML-DSA-65 sign","ML-DSA-65 verify","X25519 exchange","ML-KEM-768 encap.","ML-KEM-768 decap."]
    fig,ax=plt.subplots(figsize=(8,4.4),layout="constrained")
    for i,k in enumerate(keys):
        q=b["timing"][k];ax.plot([q["median_us"],q["p95_us"]],[i,i],color="#8fa5ad",lw=3)
        ax.scatter(q["median_us"],i,color="#0b7680",s=45,label="Median" if i==0 else None,zorder=4)
        ax.scatter(q["p95_us"],i,color="#d98032",s=55,marker="|",label="P95" if i==0 else None,zorder=4)
    ax.set_yticks(range(len(keys)),names);ax.invert_yaxis();ax.set_xscale("log");ax.set_xlabel("Time per primitive operation (µs, log scale)")
    ax.grid(axis="x",alpha=.2);ax.legend(frameon=False)
    save(fig,assets/"crypto_timing")
    s=json.loads((results/"sensitivity.json").read_text())
    fig,ax=plt.subplots(figsize=(6,3.8),layout="constrained")
    groups=[[r["risk_reduction_pct"] for r in s if r["scale"]==x] for x in (.5,1,2)]
    ax.boxplot(groups,tick_labels=["0.5×","1×","2×"],patch_artist=True,boxprops={"facecolor":"#b9e1e2"},medianprops={"color":"#005b60"})
    ax.set(xlabel="Latency and byte headroom multiplier",ylabel="Exposure reduction (%)",ylim=(0,100))
    ax.grid(axis="y",alpha=.2)
    save(fig,assets/"headroom")
    fig,ax=plt.subplots(figsize=(10,5));ax.set(xlim=(0,10),ylim=(0,5));ax.axis("off")
    def box(x,y,w,h,title,subtitle,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.05,rounding_size=0.12",
                                   fc=color,ec="#526773",lw=1.1))
        ax.text(x+w/2,y+h*.65,title,ha="center",va="center",fontsize=12,fontweight="bold",color="#123742")
        ax.text(x+w/2,y+h*.29,subtitle,ha="center",va="center",fontsize=9,color="#364d56")
    def arrow(a,b):
        ax.annotate("",xy=b,xytext=a,arrowprops=dict(arrowstyle="->",color="#5b6f79",lw=1.8))
    box(.2,3.45,2.5,1,"Inventory agent","AIBOM + PQCBOM","#e6f3f5")
    box(.2,1.9,2.5,1,"Verification agent","Independent readiness","#e6f3f5")
    box(3.35,2.65,2.7,1.05,"Quorum gate","ML-DSA signed claims","#cbebea")
    box(6.7,2.65,3.1,1.05,"Planning agent","Exposure + constraints","#cfe0f4")
    box(6.7,.65,3.1,1.05,"Evaluation agent","Synthetic truth + tests","#f9e9d4")
    arrow((2.7,3.95),(3.35,3.35));arrow((2.7,2.4),(3.35,2.98));arrow((6.05,3.17),(6.7,3.17));arrow((8.25,2.65),(8.25,1.7))
    ax.text(.2,.75,"Offline research only\nNo real payments · no deployment privileges",ha="left",va="center",fontsize=11,color="#40616c")
    save(fig,assets/"architecture")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--results",type=Path,default=Path("results"));p.add_argument("--assets",type=Path,default=Path("assets"));a=p.parse_args();run(a.results,a.assets)
