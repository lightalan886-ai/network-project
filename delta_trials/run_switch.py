"""按开发集、冻结参数、正式集的顺序复现实验。"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "switch_runs"
CFG = OUT / "config.json"


def quote(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, default=4)
    cli.add_argument("--octave")
    cli.add_argument("--raw-dir", type=Path, help="保留逐节点中间结果的目录（默认在汇总后清理）")
    args = cli.parse_args()
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    portable = HERE.parent / ".delta-runtime/octave-9.4.0-w64/mingw64/bin/octave-cli.exe"
    octave = args.octave or (str(portable) if portable.exists() else shutil.which("octave-cli"))
    if not octave or args.jobs < 1:
        cli.error("需要 octave-cli 和正整数并行度")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")

    def octave_run(command):
        subprocess.run([octave, "--quiet", "--eval", command], cwd=HERE, env=env, check=True)

    octave_run("check_switch")
    with tempfile.TemporaryDirectory(prefix="delta-switch-") as temp:
        raw = (args.raw_dir or Path(temp)).resolve()
        raw.mkdir(parents=True, exist_ok=True)
        for suite, key in (("dev", "dev_seed_range"), ("formal", "formal_seed_range")):
            first, last = cfg[key]

            def run(seed):
                octave_run(f"run_switch_seed({seed},{quote(CFG)},{quote(raw)},'{suite}')")
                return seed

            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                for seed in pool.map(run, range(first, last+1)):
                    print(f"{suite} {seed} / {last}", flush=True)
            if suite == "dev":
                for seed in range(first, last+1):
                    methods, n = cfg["methods"], cfg["nodes"]
                    matrix = np.fromfile(raw/f"main_{seed}.bin", dtype="<u2").reshape(
                        len(methods),cfg["warmup"]+cfg["observe"],n+4)
                    assert np.array_equal(matrix[methods.index("round_robin"),:,:n],
                                          matrix[methods.index("alarm_rr"),:,:n])
                    assert all(np.unique(matrix[i,:,n+2]).size == 2
                               for i,name in enumerate(methods) if name.endswith("_switch"))
                print("开发集通过。按 06 原定参数进入正式评估。", flush=True)
        from summarize_switch import summarize
        summarize(raw, OUT, cfg)


if __name__ == "__main__":
    main()
