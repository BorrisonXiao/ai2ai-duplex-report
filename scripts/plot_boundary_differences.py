"""Plot paired accuracy and unfinished-audio differences relative to the 30-second clock."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BASE=Path(__file__).resolve().parents[1]/"research/asr-comparison"
CORPORA=("AMI","ConEC","Duplex-MPE")


def draw(conditions,mobile):
    fig,axes=plt.subplots(2 if mobile else 1,1 if mobile else 2,figsize=(4.1,6.0) if mobile else (9.8,3.35))
    for ax,(metric,interval,title,unit) in zip(axes,[
        ("paired_accuracy_change_pp","accuracy_interval_pp","Fully supported answers","Difference (percentage points)"),
        ("paired_tail_change_s","tail_interval_s","Conversation still in audio","Difference (seconds)")],strict=True):
        ax.axvline(0,color="#74818a",ls=":",lw=1.3)
        for name,color,marker,offset,rows in conditions:
            for i,corpus in enumerate(CORPORA):
                v=rows[corpus]
                low,high=v[interval]
                point=v[metric]
                ax.errorbar(point,2-i+offset,xerr=[[point-low],[high-point]],fmt=marker,color=color,
                            capsize=3,lw=1.7,ms=6,markeredgewidth=1.2)
        ax.set_yticks([2,1,0],CORPORA)
        ax.set_ylim(-.45,2.45)
        ax.set_title(title,loc="left",fontsize=12,pad=9)
        ax.set_xlabel(unit,fontsize=9)
        ax.tick_params(labelsize=9,length=2)
        ax.spines[["right","top","left"]].set_visible(False)
        ax.grid(axis="x",lw=.6,color="#dde2e4")
        ax.set_axisbelow(True)
    handles=[Line2D([],[],marker=m,color=c,lw=1.4,label=n) for n,c,m,_,_ in conditions]
    fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.52,.995),frameon=False,ncols=2,fontsize=9)
    if mobile:fig.subplots_adjust(left=.23,right=.95,top=.87,bottom=.1,hspace=.63)
    else:fig.subplots_adjust(left=.11,right=.985,top=.74,bottom=.19,wspace=.45)
    out=BASE/("qa-block-differences-mobile.svg" if mobile else "qa-block-differences.svg")
    fig.savefig(out,format="svg",facecolor="white",metadata={"Date":None})
    out.write_text("\n".join(l.rstrip() for l in out.read_text().splitlines())+"\n")
    plt.close(fig)


if __name__=="__main__":
    plt.rcParams.update({"font.family":"DejaVu Sans","svg.fonttype":"none","svg.hashsalt":"qa-block-differences"})
    settings=[("VAD silence","#176087","o",.13,"live-block-scores.json","results"),
              ("Aligned sentences","#a44217","s",-.13,"sentence-qa-results.json","scores")]
    conditions=[]
    for n,color,marker,offset,path,key in settings:
        data=json.loads((BASE/path).read_text())[key]
        conditions.append((n,color,marker,offset,{r["corpus"]:r for r in data if r["split"]=="test"}))
    for mobile in (False,True):
        draw(conditions,mobile)
