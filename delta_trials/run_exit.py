"""开发集选定退出规则后，在新种子上比较旧版及两种固定策略。"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from run_switch import HERE, quote
from summarize_switch import measurements, replay, write_table

OUT = HERE / "exit_runs"


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def run_suite(suite, cfg, seeds, folder, jobs, octave):
    path = folder / (suite + ".json")
    save_json(path,cfg)
    seeds = range(seeds[0],seeds[1]+1)
    def simulate(seed):
        cmd = f"run_switch_seed({seed},{quote(path)},{quote(folder)},'{suite}')"
        subprocess.run([octave,"--quiet","--eval",cmd],cwd=HERE,check=True,
                       env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"))
        return seed
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for seed in pool.map(simulate,seeds):
            print(suite,seed,flush=True)
    runs, phases = [], []
    n, warm = cfg["nodes"], cfg["warmup"]
    length = warm+cfg["observe"]
    for scenario,sections in cfg["scenarios"].items():
        for seed in seeds:
            data=np.fromfile(folder/f"{scenario}_{seed}.bin",dtype="<u2").reshape(len(cfg["methods"]),length,n+4)
            if "alarm_rr" in cfg["methods"]:
                assert np.array_equal(data[cfg["methods"].index("round_robin"),:,:n],
                                      data[cfg["methods"].index("alarm_rr"),:,:n])
            for name,matrix in zip(cfg["methods"],data):
                key=dict(suite=suite,scenario=scenario,seed=seed,method=name)
                fb,polling,phase=matrix[:,n+1:].T
                assert np.array_equal(fb==0,matrix[:,n]==0)
                if name in cfg["exit_rules"]:
                    rule=cfg["exit_rules"][name]
                    replay(fb,polling,phase,dict(cfg,exit_consecutive_frames=rule[0],
                                                exit_total_idles=rule[1],min_poll_frames=rule[2] if len(rule)>2 else 0))
                else:
                    assert np.all(polling==int(name in ("round_robin","alarm_rr")))
                # 以生效时隙归属负载段，包含恰好发生在段首的切换。
                previous = np.r_[polling[0],polling[:-1]]
                exits = (previous==1) & (polling==0)
                changes = previous!=polling
                runs.append(dict(**key,**measurements(matrix[warm:],n),
                                 switches_per_1000=1000*changes[warm:].mean()))
                for i,(a,b,rho) in enumerate(sections,1):
                    ix=slice(warm+a-1,warm+b)
                    target=int(rho>0.5)
                    visited=np.flatnonzero(polling[ix]==target)
                    phases.append(dict(**key,part=i,start=a,end=b,rho=rho,**measurements(matrix[ix],n),
                                       exits=int(exits[ix].sum()),target_poll=target,
                                       delay=int(visited[0]) if visited.size else "",missed=int(not visited.size)))
    return runs,phases


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs",type=int,default=4)
    cli.add_argument("--octave")
    args=cli.parse_args()
    portable=HERE.parent/".delta-runtime/octave-9.4.0-w64/mingw64/bin/octave-cli.exe"
    octave=args.octave or (str(portable) if portable.exists() else shutil.which("octave-cli"))
    if not octave or args.jobs<1:
        cli.error("需要 octave-cli 和正整数并行度")
    plan=json.loads((OUT/"plan.json").read_text(encoding="utf-8"))
    cfg=json.loads((OUT/plan["base_config"]).read_text(encoding="utf-8"))
    cfg["exit_rules"]=plan["exit_rules"]
    subprocess.run([octave,"--quiet","--eval","check_switch"],cwd=HERE,check=True)
    with tempfile.TemporaryDirectory(prefix="delta-exit-") as temp:
        folder=Path(temp)
        names=list(cfg["exit_rules"])
        dev_cfg=dict(cfg,methods=names,scenarios={"main":cfg["scenarios"]["main"]})
        dev,dev_phases=run_suite("dev",dev_cfg,plan["dev_seeds"],folder,args.jobs,octave)
        with (HERE/"switch_runs/runs.csv").open(encoding="utf-8") as f:
            history={int(r["seed"]):float(r["over5"]) for r in csv.DictReader(f)
                     if r["suite"]=="dev" and r["method"]=="bisect_switch" and r["scenario"]=="main"}
        assert all(r["over5"]==history[r["seed"]] for r in dev if r["method"]=="old")
        means={name:float(np.mean([r["over5"] for r in dev if r["method"]==name])) for name in names}
        chosen=min(names,key=means.get)
        methods=list(dict.fromkeys([*plan["formal_controls"],chosen]))
        save_json(OUT/"frozen.json",dict(selected=chosen,dev_over5=means,methods=methods,
                                        exit_rule=cfg["exit_rules"][chosen],formal_seeds=plan["formal_seeds"]))
        print("冻结",chosen,means,flush=True)
        write_table(OUT/"dev_runs.csv",dev)
        write_table(OUT/"dev_phases.csv",dev_phases)
        formal,phases=run_suite("formal",dict(cfg,methods=methods),plan["formal_seeds"],folder,args.jobs,octave)
    write_table(OUT/"runs.csv",formal)
    write_table(OUT/"phases.csv",phases)
    from summarize_exit import summarize
    summarize(OUT,formal,phases,chosen)


if __name__=="__main__":
    main()
