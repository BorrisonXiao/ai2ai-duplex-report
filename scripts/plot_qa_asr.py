"""Draw the held-out ASR and answer accuracy figure from the published numeric data."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BASE = Path(__file__).resolve().parents[1]/'research/asr-comparison'
CORPORA = ('AMI','ConEC','Duplex-MPE')
STYLES = [('wer','WER','#145784','o','-'),('cpwer','Speaker-attributed WER','#a74416','s','--')]


def draw(data, stacked, directory=BASE, name="qa-asr-accuracy"):
    shape = (3,1) if stacked else (1,3)
    size = (3.9,7.8) if stacked else (9.6,3.65)
    fig,axes = plt.subplots(*shape,figsize=size,sharex=True,sharey=True)
    max_mean = max(p['mean_error_rate'] for d in data.values() for metric in d['error_bands'].values() for p in metric['points'])
    xmax = 10*math.ceil((max_mean*100+1)/10)
    for ax,corpus in zip(axes,CORPORA,strict=True):
        dataset = data[corpus]
        ax.set_title(f"{corpus}  ·  {dataset['requests']:,} questions",fontsize=10.2,fontweight='bold',loc='left',pad=8)
        for key,label,color,marker,style in STYLES:
            points = dataset['error_bands'][key]['points']
            x = [p['mean_error_rate']*100 for p in points]
            y = [p['accuracy']*100 for p in points]
            for xi,p in zip(x,points,strict=True):
                lo,hi = [100*v for v in p['ci95']]
                ax.vlines(xi,lo,hi,color=color,linewidth=1,alpha=.72)
                ax.hlines([lo,hi],xi-.55,xi+.55,color=color,linewidth=1,alpha=.72)
            ax.plot(x,y,color=color,marker=marker,linestyle=style,linewidth=1.65,markersize=5.6,
                    markeredgecolor='white',markeredgewidth=.65,zorder=3)
        ax.set_xlim(0,xmax)
        ax.set_ylim(0,103)
        ax.set_yticks(range(0,101,20))
        ax.set_xticks(range(0,xmax+1,10))
        ax.spines[['top','right']].set_visible(False)
        for side in ('left','bottom'):
            ax.spines[side].set_color('#84909a')
        ax.tick_params(colors='#34424d',length=3,labelsize=9)
        ax.grid(axis='y',color='#d9e1e6',linewidth=.65)
        ax.set_axisbelow(True)
    fig.legend(handles=[Line2D([],[],color=color,marker=marker,linestyle=line,label=label)
                        for _,label,color,marker,line in STYLES],loc='upper center',bbox_to_anchor=(.51,1),
               frameon=False,ncols=2,fontsize=9.8)
    if stacked:
        fig.subplots_adjust(left=.17,right=.97,top=.91,bottom=.085,hspace=.34)
        fig.supylabel('Fully supported answers (%)',x=.012,fontsize=10)
        fig.supxlabel('Mean transcript error rate (%)',y=.023,fontsize=10)
    else:
        fig.subplots_adjust(left=.083,right=.985,top=.76,bottom=.20,wspace=.18)
        axes[0].set_ylabel('Fully supported answers (%)',fontsize=10)
        fig.supxlabel('Mean transcript error rate (%)',y=.048,fontsize=10)
    filename = name + ("-mobile.svg" if stacked else ".svg")
    path = directory/filename
    fig.savefig(path,format='svg',facecolor='white',metadata={'Date':None})
    path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')
    plt.close(fig)


if __name__=='__main__':
    plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none','svg.hashsalt':'qa-asr-accuracy'})
    data=json.loads((BASE/'qa-asr-correlations.json').read_text())['by_corpus']
    for stacked in (False,True):
        draw(data,stacked)
