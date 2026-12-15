"""在普通 PC 上运行最终实验。各场景单独写入文件，成功后才替换已有结果。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "final_runs"
# 场景名、节点数、负载、擦除率、K、种子区间。新种子用于独立复核与负载扫描。
CASES = (
    [(f"size16_r{r}", 16, r, .05, 40, "1:12") for r in (.1, .5, .8)]
    + [(f"loss{e}_r{r}", 8, r, e, 20, "1:12") for e in (0, .15) for r in (.5, .8)]
    + [(f"threshold{k}", 8, .5, .05, k, "1:12") for k in (12, 28)]
    + [(f"holdout_r{r}", 8, r, .05, 20, "13:24") for r in (.5, .6, .7, .8)]
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--octave", default=None)
    args = parser.parse_args()
    portable = HERE.parent / ".delta-runtime/octave-9.4.0-w64/mingw64/bin/octave-cli.exe"
    octave = args.octave or (str(portable) if portable.exists() else shutil.which("octave-cli"))
    if not octave or args.jobs < 1:
        parser.error("请指定有效的 Octave 命令和正数并行度")
    OUT.mkdir(exist_ok=True)

    def run(case):
        if case is None:
            subprocess.run([octave, "--quiet", "--eval", "run_cr_experiment('cold',0.8)"],
                           cwd=HERE, check=True)
            return
        name, n, rho, epsilon, k, seeds = case
        with tempfile.TemporaryDirectory(dir=OUT) as staging:
            result = Path(staging) / "result.csv"
            path = result.as_posix().replace("'", "''")
            command = f"run_trials({n},{seeds},6000,{rho},{epsilon},{k},'{path}')"
            subprocess.run([octave, "--quiet", "--eval", command], cwd=HERE, check=True)
            os.replace(result, OUT / f"{name}.csv")
        print(f"完成 {name}", flush=True)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, [None, *CASES]))


if __name__ == "__main__":
    main()
