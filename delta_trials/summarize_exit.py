"""逐种子配对估计、场景汇总及课程报告用图。"""
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np
from summarize_switch import font_manager, plt, write_table


def summarize(out,runs,phases,chosen):
    groups=defaultdict(dict)
    for row in runs:
        group=groups[row["scenario"],row["method"]]
        seed=int(row["seed"])
        assert seed not in group
        group[seed]=row
    summary=[]
    for (scenario,name),seeds in groups.items():
        metrics=("over5","mean_age","worst_node_over5","attempts_per_slot","poll_fraction","switches_per_1000")
        averages={k:np.mean([float(r[k]) for r in seeds.values()]) for k in metrics}
        summary.append(dict(scenario=scenario,method=name,seeds=len(seeds),**averages))
    write_table(out/"scenario_summary.csv",summary)
    seg_groups=defaultdict(list)
    for row in phases:
        seg_groups[row["scenario"],row["method"],int(row["part"])].append(row)
    phase_summary=[]
    for (sc,name,part),rows in seg_groups.items():
        delay=[int(r["delay"]) for r in rows if r["delay"]!=""]
        metrics=("over5","poll_fraction","exits")
        phase_summary.append(dict(scenario=sc,method=name,part=part,rho=rows[0]["rho"],
                                  **{k:np.mean([float(r[k]) for r in rows]) for k in metrics},
                                  mean_delay=np.mean(delay) if delay else "",
                                  max_delay=max(delay) if delay else "",already=sum(d==0 for d in delay),
                                  missed=len(rows)-len(delay),seeds=len(rows)))
    write_table(out/"phase_summary.csv",phase_summary)
    comparisons=[]
    for (sc,base),a in groups.items():
        if base==chosen:
            continue
        b=groups[sc,chosen]
        assert a.keys()==b.keys() and len(a)==24
        for metric,scale in (("over5",100),("mean_age",1),("attempts_per_slot",1)):
            d=np.array([scale*(float(a[s][metric])-float(b[s][metric])) for s in sorted(a)])
            half=2.0686576104190406*np.std(d,ddof=1)/np.sqrt(len(d))
            comparisons.append(dict(scenario=sc,baseline=base,selected=chosen,metric=metric,
                                    mean_diff=d.mean(),low95=d.mean()-half,high95=d.mean()+half,
                                    wins=int(sum(d>0)),ties=int(sum(d==0)),seeds=len(d)))
    write_table(out/"paired.csv",comparisons)
    make_plot(out,summary,comparisons,chosen)
    for r in comparisons:
        if r["scenario"]=="main" and r["metric"]=="over5":
            print(r,flush=True)


def make_plot(out,summary,comparisons,chosen):
    installed={f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"]=next((f for f in ("Microsoft YaHei","Noto Sans CJK SC","SimHei")
                                     if f in installed),"DejaVu Sans")
    plt.rcParams["axes.unicode_minus"]=False
    fig,(bars,intervals)=plt.subplots(2,1,figsize=(9,6.6),height_ratios=[1.4,1],constrained_layout=True)
    scenarios=["main","medium","heavy","burst","near"]
    labels={"bisect":"固定二分","round_robin":"固定轮询","old":"原退出规则"}
    labels[chosen]="选定退出规则"
    methods=list(dict.fromkeys(["bisect","round_robin","old",chosen]))
    x=np.arange(len(scenarios))
    lookup={(r["scenario"],r["method"]):r["over5"] for r in summary}
    for i,(name,color) in enumerate(zip(methods,["#a1b6c6","#515b89","#d99350","#138577"])):
        bars.bar(x+(i-(len(methods)-1)/2)*.19,[100*lookup[s,name] for s in scenarios],.18,
                 color=color,label=labels[name])
    bars.set(xticks=x,xticklabels=["中—重—中","恒定中载","恒定重载","短突发","中—较高—中"],
             ylabel="AoII > 5 的节点时隙占比（%）",title="五种负载场景 · 24 个新种子的均值")
    bars.legend(ncol=2,fontsize=9)
    paired=[r for r in comparisons if r["scenario"]=="main" and r["metric"]=="over5"
            and r["baseline"]!="alarm_rr"]
    for i,r in enumerate(paired):
        intervals.errorbar(r["mean_diff"],i,xerr=[[r["mean_diff"]-r["low95"]],[r["high95"]-r["mean_diff"]]],
                           fmt="o",color="#117569",capsize=5)
    intervals.axvline(0,color="#6b747a",lw=1,ls="--")
    intervals.set(yticks=range(len(paired)),yticklabels=[labels[r["baseline"]] for r in paired],
                  ylim=(-.5,len(paired)-.5),xlabel="对照减去选定规则（百分点，正值表示选定规则更好）",
                  title="主场景 · 配对均值与 95% 置信区间")
    fig.savefig(out/"exit_results.png",dpi=170)
    plt.close(fig)


if __name__=="__main__":
    out=Path(__file__).resolve().parent/"exit_runs"
    def read(name):
        with (out/name).open(encoding="utf-8",newline="") as f:
            return list(csv.DictReader(f))
    frozen=json.loads((out/"frozen.json").read_text(encoding="utf-8"))
    summarize(out,read("runs.csv"),read("phases.csv"),frozen["selected"])
