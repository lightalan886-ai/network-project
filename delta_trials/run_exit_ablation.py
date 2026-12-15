"""主场景机制对照：采用相同的最短轮询时长，再按原来的连续两轮判据退出。"""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from run_exit import HERE, OUT, run_suite, write_table


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--octave")
    args=parser.parse_args()
    portable=HERE.parent/".delta-runtime/octave-9.4.0-w64/mingw64/bin/octave-cli.exe"
    octave=args.octave or (str(portable) if portable.exists() else shutil.which("octave-cli"))
    if not octave or args.jobs<1:
        parser.error("需要 octave-cli 和正整数并行度")
    plan=json.loads((OUT/"plan.json").read_text(encoding="utf-8"))
    frozen=json.loads((OUT/"frozen.json").read_text(encoding="utf-8"))
    rounds,required=frozen["exit_rule"]
    if not required:
        parser.error("此机制对照适用于累计空闲规则")
    cfg=json.loads((OUT/plan["base_config"]).read_text(encoding="utf-8"))
    cfg.update(methods=["min_hold"],exit_rules={"min_hold":[2,0,rounds]},scenarios={"main":cfg["scenarios"]["main"]})
    subprocess.run([octave,"--quiet","--eval","check_switch"],cwd=HERE,check=True)
    with tempfile.TemporaryDirectory(prefix="delta-exit-control-") as temp:
        runs,phases=run_suite("ablation",cfg,frozen["formal_seeds"],Path(temp),args.jobs,octave)
    write_table(OUT/"ablation_runs.csv",runs)
    write_table(OUT/"ablation_phases.csv",phases)
    with (OUT/"runs.csv").open(encoding="utf-8") as f:
        formal={(int(r["seed"]),r["method"]):float(r["over5"]) for r in csv.DictReader(f) if r["scenario"]=="main"}
    rows=[]
    for base,method in [("old","min_hold"),("min_hold",frozen["selected"])]:
        ds=[]
        for r in runs:
            values={m:formal[r["seed"],m] for m in ("old",frozen["selected"])}
            values["min_hold"]=r["over5"]
            ds.append(100*(values[base]-values[method]))
        assert len(ds)==24
        mean=np.mean(ds)
        half=2.0686576104190406*np.std(ds,ddof=1)/np.sqrt(len(ds))
        rows.append(dict(baseline=base,method=method,mean_pp=mean,low95=mean-half,high95=mean+half,
                         wins=sum(d>0 for d in ds),ties=sum(d==0 for d in ds),seeds=len(ds)))
    write_table(OUT/"ablation_paired.csv",rows)


if __name__=="__main__":
    main()
