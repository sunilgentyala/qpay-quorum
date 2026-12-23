"""Render a standalone v2 architecture diagram for the repository."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
def main(assets):
    assets.mkdir(parents=True,exist_ok=True)
    fig,ax=plt.subplots(figsize=(10.4,5.8));fig.patch.set_facecolor("#F4F7FA");ax.set_facecolor("#F4F7FA")
    ax.set(xlim=(0,10.4),ylim=(0,5.8));ax.axis("off")
    ax.text(.42,5.35,"QPay-Quorum",fontsize=24,weight="bold",color="#132B42")
    ax.text(.44,5.01,"Evidence-gated migration research architecture",fontsize=11,color="#506B7F")
    def box(x,y,w,h,title,body,fc="#FFFFFF",edge="#C5D6DF"):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.045,rounding_size=.13",facecolor=fc,edgecolor=edge,linewidth=1.2))
        ax.text(x+.16,y+h-.23,title,fontsize=11.2,weight="bold",color="#173C54",va="top")
        ax.text(x+.16,y+h-.58,body,fontsize=9.0,linespacing=1.35,color="#446075",va="top")
    def arrow(a,b,style="solid"):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle="-|>",mutation_scale=14,linewidth=1.35,linestyle=style,color="#6D8395",shrinkA=2,shrinkB=2))
    box(.42,3.50,2.65,1.18,"AIBOM + PQCBOM","Agent provenance\nCrypto dependencies")
    box(.42,1.95,2.65,1.18,"Three evidence roles","Inventory · runtime · verify\nPinned ML-DSA-65 keys")
    box(3.55,2.68,2.93,1.53,"Readiness gate","Snapshot and epoch binding\nDistinct role checks\nThreshold experiment",fc="#E7F4F3",edge="#64A7A8")
    box(6.98,2.68,2.97,1.53,"Migration planner","Wave releases & budgets\nComplete / partial inventory\nJoint robust MILP",fc="#E9EFF9",edge="#8FAAD4")
    box(3.55,.54,2.93,1.48,"Assurance analysis","Threshold reliability\nShared-error sensitivity\nLocal evidence tests")
    box(6.98,.54,2.97,1.48,"Evaluation & replay","Full-graph exposure\nLocal crypto records / queues\nCPU tests & frozen results")
    arrow((3.07,4.08),(3.55,3.68));arrow((3.07,2.52),(3.55,3.15));arrow((6.48,3.45),(6.98,3.45),"dashed");arrow((5.02,2.68),(5.02,2.02));arrow((8.46,2.68),(8.46,2.02));arrow((6.48,1.28),(6.98,1.28))
    ax.text(.43,.70,"Offline research only",fontsize=11,weight="bold",color="#173C54")
    ax.text(.43,.43,"Dashed link: conceptual integration.\nNo live payments or LLM deployment.",fontsize=9,color="#506B7F")
    fig.subplots_adjust(left=0,right=1,top=1,bottom=0)
    for ext in ("png","pdf"):fig.savefig(assets/f"architecture_v2.{ext}",dpi=185,facecolor=fig.get_facecolor())
    plt.close(fig)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--assets",type=Path,default=Path("assets"));main(p.parse_args().assets)
