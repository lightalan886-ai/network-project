"""汇总 8 节点 CR 配对实验，核对既有基线并生成答辩用图。"""
import csv
import math
from pathlib import Path
from statistics import mean, stdev

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
METHODS = ("random", "poll", "bisect")
LABELS = {"random": "概率重传", "poll": "逐个重试", "bisect": "二分重传"}
COLORS = {"random": "#af4f24", "poll": "#536b8e", "bisect": "#0b7869"}


def read_rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def paired_interval(differences):
    assert len(differences) == 12
    margin = 2.200985 * stdev(differences) / math.sqrt(len(differences))
    center = mean(differences)
    return center, center - margin, center + margin


def nearest_rank(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def main():
    old = {(r["method"], r["seed"]): r for r in read_rows("trials_N8.csv") if r["load"] == "0.5"}
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(10, 4.1), layout="constrained")
    for startup in ("cold", "author"):
        runs = read_rows(f"cr_seeds_{startup}.csv")
        events = read_rows(f"cr_episodes_{startup}.csv")
        assert len(runs) == 36
        if startup == "cold":
            for r in runs:
                for field in ("mean_age", "over5", "attempts_per_slot"):
                    assert r[field] == old[r["method"], r["seed"]][field]
        risk = {}
        means_by_seed = {}
        for method in METHODS:
            rows = sorted((r for r in runs if r["method"] == method), key=lambda r: int(r["seed"]))
            assert [int(r["seed"]) for r in rows] == list(range(1, 13))
            risk[method] = [100 * float(r["over5"]) for r in rows]
            sample = [e for e in events if e["method"] == method]
            whole = [e for e in sample if e["acked"] == "1" and e["left_boundary"] == "0"]
            times = [int(e["observed_cr_slots"]) for e in whole]
            failures = [mean(int(e[key]) for e in whole) for key in ("idle", "collision", "erasure")]
            assert math.isclose(sum(failures) + 1, mean(times))
            left = sum(e["left_boundary"] == "1" for e in sample)
            right = sum(e["acked"] == "0" for e in sample)
            seeds = {}
            for r in rows:
                durations = [int(e["observed_cr_slots"]) for e in whole if e["seed"] == r["seed"]]
                if durations:
                    seeds[int(r["seed"])] = mean(durations)
            means_by_seed[method] = seeds
            print(startup, method, "complete,left,right", len(whole), left, right,
                  "mean,p50,p95", mean(times), nearest_rank(times, .5), nearest_rank(times, .95),
                  "idle,coll,erase", failures, "over5%", mean(risk[method]))
            print("boundary episodes", [(e["seed"], e["trigger_slot"], e["observed_cr_slots"], e["acked"], e["left_boundary"])
                                        for e in sample if e["left_boundary"] == "1" or e["acked"] == "0"])
            if startup == "cold":
                for group in (1, 2, 3):
                    subset = [int(e["observed_cr_slots"]) for e in whole if min(3, int(e["members"])) == group]
                    if subset:
                        print("entry members", group, len(subset), mean(subset))
                support = range(0, 13)
                ax.step(support, [100 * sum(t <= k for t in times) / len(times) for k in support],
                        where="post", label=LABELS[method], color=COLORS[method], lw=2)
            if method != "poll":
                label = "统一初态" if startup == "cold" else "随机启动"
                bx.plot(range(1, 13), risk[method], label=f"{LABELS[method]} · {label}",
                        color=COLORS[method], linestyle="--" if startup == "cold" else "-",
                        marker=None if startup == "cold" else "o", markersize=3)
        deltas = [a-b for a, b in zip(risk["random"], risk["bisect"])]
        print("over5 paired differences (pp)", deltas, "interval", paired_interval(deltas))
        if startup == "cold":
            cr_delta = [means_by_seed["random"][i] - means_by_seed["bisect"][i] for i in range(1, 13)]
            print("mean CR paired differences", cr_delta, "interval", paired_interval(cr_delta))
    ax.set(title="统一初态下，完整重传轮次的用时", xlabel="进入重传后经过的时隙数",
           ylabel="已收到首次 ACK 的轮次（%）", xlim=(0, 12), ylim=(0, 103))
    bx.set(title="启动方式对长期未报告异常的影响", xlabel="配对随机种子",
           ylabel="AoII 超过 5 的节点时隙占比（%）", xticks=range(1, 13))
    for axis in (ax, bx):
        axis.grid(axis="y", alpha=.2)
        axis.legend(fontsize=8)
    fig.savefig(ROOT / "cr_mechanism.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
