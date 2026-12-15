"""离线重放公开反馈，核对切换过程，按独立种子汇总并作图。"""
from collections import deque
import csv
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def replay(feedback, polling, phases, cfg):
    """独立实现。仅用反馈推导阶段和模式，实际模式/阶段只用于断言。"""
    n, window = cfg["nodes"], cfg["window"]
    history = deque(maxlen=window)
    frame_window = deque(maxlen=cfg["exit_consecutive_frames"])
    total_required = cfg.get("exit_total_idles",0)
    frames_since_entry = 0
    mode = phase = frame_slots = frame_idle = streak = 0
    pending = False
    events = []
    for t, (fb, actual, reported) in enumerate(zip(feedback.tolist(), polling.tolist(),
                                                    phases.tolist()), 1):
        assert mode == actual, (t, mode, actual)
        if mode:
            frame_slots += 1
            frame_idle += fb == 0
            if frame_slots == n:
                streak = streak+1 if frame_idle >= cfg["exit_idle_nodes_per_frame"] else 0
                frame_window.append(frame_idle)
                frames_since_entry += 1
                leave = (streak >= cfg["exit_consecutive_frames"] and
                         frames_since_entry >= cfg.get("min_poll_frames",0))
                if total_required:
                    leave = len(frame_window)==frame_window.maxlen and sum(frame_window)>=total_required
                if leave:
                    events.append((t, t+1, "exit_poll", phase, frame_idle, streak))
                    mode = streak = 0
                    history.clear()
                    frame_window.clear()
                    frames_since_entry = 0
                frame_slots = frame_idle = 0
        else:
            if fb == 2:
                phase = 2
            elif fb == 1:
                phase = max(0,phase-1)
            elif phase == 1:
                phase = 0
            history.append(fb == 0)
            idle = sum(history)
            eligible = len(history)==window and idle < cfg["entry_idle_fraction_strictly_below"]*window
            if eligible:
                if not pending:
                    events.append((t, "", "threshold_met", phase, idle, 0))
                    if phase:
                        events.append((t, "", "deferred", phase, idle, 0))
                pending = True
                if phase == 0:
                    events.append((t, t+1, "enter_poll", phase, idle, 0))
                    mode = 1
                    pending = False
            elif pending:
                events.append((t, "", "threshold_lost", phase, idle, 0))
                pending = False
        assert phase == reported, (t, phase, reported)
    return events


def measurements(block, n):
    age = block[:, :n]
    aged = age > 5
    return dict(over5=aged.mean(), mean_age=age.mean(), worst_node_over5=aged.mean(axis=0).max(),
                attempts_per_slot=block[:,n].mean(), poll_fraction=block[:,n+2].mean())


def summarize(raw, out, cfg):
    n = cfg["nodes"]
    warm, obs = cfg["warmup"], cfg["observe"]
    length = warm+obs
    runs, segments, events = [], [], []
    main_traces = {}
    with gzip.open(out/"trace_seed37.csv.gz","wt",newline="",encoding="utf-8") as trace_file:
        trace = csv.writer(trace_file)
        trace.writerow(["scenario","method","slot","observation_slot","rho","polling","feedback",
                        "attempts","nodes_over5","phase_after"])
        for suite, key in (("dev","dev_seed_range"),("formal","formal_seed_range")):
            first, last = cfg[key]
            scenarios = ["main"] if suite=="dev" else cfg["scenarios"]
            for scenario in scenarios:
                sections = cfg["scenarios"][scenario]
                rho = np.full(length, sections[0][2])
                for start,end,load in sections:
                    rho[warm+start-1:warm+end] = load
                for seed in range(first,last+1):
                    data = np.fromfile(raw/f"{scenario}_{seed}.bin", dtype="<u2").reshape(
                        len(cfg["methods"]),length,n+4)
                    assert np.array_equal(data[4,:,:n],data[5,:,:n])
                    for method, matrix in zip(cfg["methods"],data):
                        base = dict(suite=suite,scenario=scenario,seed=seed,method=method)
                        attempts,feedback,polling,phase = matrix[:,n:].T
                        assert np.array_equal(attempts==0,feedback==0)
                        assert np.all(attempts[feedback==1]==1)
                        assert np.all(attempts[polling==1]<=1)
                        if method.endswith("_switch"):
                            for t,effect,event,ph,idles,streak in replay(feedback,polling,phase,cfg):
                                events.append(dict(**base,decision_slot=t,effective_slot=effect,
                                                   event=event,phase_after=ph,idles=idles,
                                                   consecutive_idle_frames=streak))
                        else:
                            assert (polling==int(method in ("round_robin","alarm_rr"))).all()
                        # 变化索引加 1 是生效时隙的零基下标。排除观察边缘截断的轮询段。
                        changes = np.flatnonzero(polling[1:] != polling[:-1])+1
                        durations = [b-a for a,b in zip(changes,changes[1:])
                                     if polling[a] and warm<=a and b<=length]
                        runs.append(dict(**base,**measurements(matrix[warm:],n),
                                         switches_per_1000=np.sum(changes>=warm)*1000/obs,
                                         complete_poll_episodes=len(durations),
                                         complete_poll_slots=sum(durations)))
                        for j,(start,end,load) in enumerate(sections):
                            windows = [("phase",end)]
                            if j:
                                windows.append(("transition128",min(obs,start+cfg["transition_window"]-1)))
                            for kind,stop in windows:
                                block = matrix[warm+start-1:warm+stop]
                                target = int(load>0.5)
                                matches = np.flatnonzero(block[:,n+2]==target)
                                segments.append(dict(**base,part=j+1,kind=kind,start=start,end=stop,
                                                     initial_rho=load,**measurements(block,n),
                                                     target_poll=target,target_fraction=len(matches)/len(block),
                                                     first_target_delay=int(matches[0]) if len(matches) else "",
                                                     missed=int(not len(matches))))
                        if suite=="formal" and seed==37:
                            totals=(matrix[:,:n]>5).sum(axis=1)
                            trace.writerows((scenario,method,i+1,i+1-warm,rho[i],polling[i],
                                             feedback[i],attempts[i],totals[i],phase[i]) for i in range(length))
                            if scenario=="main":
                                main_traces[method] = (totals[warm:],polling[warm:])
    write_table(out/"runs.csv",runs)
    write_table(out/"segments.csv",segments)
    write_table(out/"switch_events.csv",events)
    formal=[r for r in runs if r["suite"]=="formal"]
    grouped=[]
    for scenario in cfg["scenarios"]:
        for method in cfg["methods"]:
            group=[r for r in formal if r["scenario"]==scenario and r["method"]==method]
            cols=("over5","mean_age","worst_node_over5","attempts_per_slot","poll_fraction","switches_per_1000")
            episodes=sum(r["complete_poll_episodes"] for r in group)
            grouped.append(dict(scenario=scenario,method=method,seeds=len(group),
                                **{k:np.mean([r[k] for r in group]) for k in cols},
                                complete_poll_episodes=episodes,mean_complete_poll_slots=(
                                    sum(r["complete_poll_slots"] for r in group)/episodes if episodes else "")))
    write_table(out/"scenario_summary.csv",grouped)
    comparisons = []
    seed_diffs = {}
    pairs = [("bisect","bisect_switch"),("round_robin","bisect_switch"),("random","random_switch"),
             ("random_switch","bisect_switch"),("random","bisect")]
    for scenario in cfg["scenarios"]:
        for baseline,method in pairs:
            def series(name):
                return {r["seed"]: r["over5"] for r in formal if r["scenario"]==scenario and r["method"]==name}
            a,b = series(baseline),series(method)
            assert a.keys()==b.keys() and len(a)==24
            seeds=sorted(a)
            d=np.array([100*(a[s]-b[s]) for s in seeds])
            # t(0.975,23)，主比较逐项检验。独立单位为整条种子轨迹。
            half=2.0686576104190406*d.std(ddof=1)/np.sqrt(len(d))
            comparisons.append(dict(scenario=scenario,baseline=baseline,method=method,
                                    mean_pp=d.mean(),low95=d.mean()-half,high95=d.mean()+half,
                                    wins=int(sum(d>0)),ties=int(sum(d==0)),seeds=len(d)))
            if scenario=="main":
                seed_diffs[baseline,method]=(seeds,d,d.mean(),half)
    write_table(out/"paired.csv",comparisons)
    secondary=[]
    main=[r for r in formal if r["scenario"]=="main"]
    for metric,scale in (("mean_age",1),("attempts_per_slot",1),("worst_node_over5",100)):
        for baseline in ("bisect","round_robin","alarm_rr"):
            a={r["seed"]:r[metric] for r in main if r["method"]==baseline}
            d=np.array([scale*(a[r["seed"]]-r[metric]) for r in main if r["method"]=="bisect_switch"])
            half=2.0686576104190406*d.std(ddof=1)/np.sqrt(len(d))
            secondary.append(dict(scenario="main",baseline=baseline,method="bisect_switch",
                                  metric=metric,scale=scale,mean_diff=d.mean(),low95=d.mean()-half,
                                  high95=d.mean()+half,wins=int(sum(d>0)),seeds=len(d)))
    write_table(out/"secondary_paired.csv",secondary)
    make_plots(out, cfg, main_traces, seed_diffs)
    print(f"通过逐时隙重放。保存 {len(runs)} 条运行记录，{len(segments)} 条分段记录，{len(events)} 条事件。",flush=True)
    for row in comparisons[:2]:
        print(row,flush=True)


def make_plots(out,cfg,traces,diffs):
    installed={font.name for font in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"]=next((f for f in ("Microsoft YaHei","Noto Sans CJK SC","SimHei")
                                     if f in installed),"DejaVu Sans")
    plt.rcParams["axes.unicode_minus"]=False
    slots=np.arange(1,cfg["observe"]+1)
    rho=np.zeros(len(slots))
    for a,b,v in cfg["scenarios"]["main"]:
        rho[a-1:b]=v
    fig,axes=plt.subplots(3,1,sharex=True,figsize=(11,6.6),height_ratios=(1,1,3),
                          constrained_layout=True)
    axes[0].step(slots,rho,where="mid",color="#555555")
    axes[0].set(yticks=[.5,.8],ylabel="负载 ρ")
    axes[1].fill_between(slots,0,traces["bisect_switch"][1],step="mid",color="#178074")
    axes[1].set(yticks=[0,1],yticklabels=["竞争","轮询"],ylabel="切换模式")
    win=cfg["transition_window"]
    for method,label,color in [("bisect","固定二分","#bb6128"),
                               ("round_robin","固定轮询","#555a9c"),
                               ("bisect_switch","二分＋切换","#067462")]:
        y=np.convolve(traces[method][0],np.ones(win)/win,mode="valid")*100/cfg["nodes"]
        axes[2].plot(slots[win-1:],y,label=label,color=color,linewidth=1.1)
    axes[2].set(ylabel="AoII > 5 的节点时隙占比（%）",xlabel="观察时隙（过去 128 个时隙的窗口终点）")
    axes[2].legend(ncol=3,fontsize=9)
    for ax in axes:
        for boundary in (2001,4001):
            ax.axvline(boundary,color="#888888",ls=":",lw=.8)
        ax.set_xlim(1,len(slots))
    fig.suptitle("中载—重载—中载：同一条轨迹上的负载、切换与告警积压（种子 37）")
    fig.savefig(out/"main_trace.png",dpi=170)
    plt.close(fig)
    fig,axes=plt.subplots(2,1,sharex=True,figsize=(10,6),constrained_layout=True)
    for ax,baseline,title in zip(axes,["bisect","round_robin"],["固定二分","固定轮询"]):
        seeds,d,mean,half=diffs[baseline,"bisect_switch"]
        ax.axhline(0,color="#555555",lw=1)
        ax.axhspan(mean-half,mean+half,color="#5bb5a5",alpha=.22,label="配对均值的 95% 置信区间")
        ax.axhline(mean,color="#067462",label="均值")
        ax.scatter(seeds,d,color="#254969",s=20,zorder=3,label="单个种子的差值")
        ax.set(title=f"{title}减去二分＋切换：正值表示切换后超阈值占比更低",ylabel="差值（百分点）")
    axes[0].legend(ncol=3,fontsize=8,loc="lower left")
    axes[1].set(xlabel="正式评估的随机种子",xticks=seeds[::2])
    fig.savefig(out/"main_paired.png",dpi=170)
    plt.close(fig)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw",type=Path)
    args=parser.parse_args()
    out=Path(__file__).resolve().parent/"switch_runs"
    summarize(args.raw,out,json.loads((out/"config.json").read_text(encoding="utf-8")))
