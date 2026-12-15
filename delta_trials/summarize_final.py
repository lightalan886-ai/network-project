"""从逐种子和逐轮 CSV 重建最终表格与两张结果图。"""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_cr import paired_interval, nearest_rank
from run_final import CASES

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "final_runs"
METHODS = ("random", "poll", "bisect", "round_robin")
LABELS = ("原 DELTA", "冲突内逐个重试", "冲突内二分", "全程轮询")
COLORS = ("#AF4E27", "#677986", "#00776D", "#334C89")


def read(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def summarize():
    groups = defaultdict(dict)

    def collect(rows, n, eps, k, seeds):
        for row in rows:
            assert int(row["N"]) == n
            key = (n, float(row["load"]), eps, k, seeds)
            slot = (row["method"], int(row["seed"]))
            assert slot not in groups[key]
            groups[key][slot] = row

    for n in (4, 8):
        collect(read(ROOT / f"trials_N{n}.csv"), n, .05, round(2.5*n), "1:12")
    for name, n, rho, eps, k, seeds in CASES:
        rows = read(OUT / f"{name}.csv")
        assert len(rows) == 48
        for r in rows:
            assert (float(r["load"]), float(r["epsilon"]), int(r["K"]), int(r["L"]), int(r["warmup"])) == (rho, eps, k, 6000, 1000)
        collect(rows, n, eps, k, seeds)

    results = {}
    for key, rows in sorted(groups.items()):
        n, rho, eps, k, seeds = key
        first, last = map(int, seeds.split(":"))
        assert set(rows) == {(m, s) for m in METHODS for s in range(first, last+1)}
        item = dict(N=n, load=rho, epsilon=eps, K=k, seeds=seeds)
        risks = {}
        for method in METHODS:
            sample = [rows[method, s] for s in range(first, last+1)]
            risks[method] = np.array([float(r["over5"]) * 100 for r in sample])
            item[method+"_pct"] = mean(risks[method])
            item[method+"_mean_age"] = mean(float(r["mean_age"]) for r in sample)
            item[method+"_attempts"] = mean(float(r["attempts_per_slot"]) for r in sample)
            item[method+"_idle_pct"] = 100 * mean(float(r["idle"]) for r in sample)
            item[method+"_collision_pct"] = 100 * mean(float(r["collision"]) for r in sample)
            item[method+"_worst_node_pct"] = (100 * mean(float(r["worst_node_over5"]) for r in sample)
                                              if "worst_node_over5" in sample[0] else "")
        for method in ("random", "round_robin"):
            diff = risks[method] - risks["bisect"]
            avg, lo, hi = paired_interval(diff)
            item.update({f"{method}_minus_bisect_pp": avg, f"{method}_lo": lo, f"{method}_hi": hi,
                         f"{method}_bisect_wins": int(sum(diff > 0))})
        results[key] = item
    write(OUT / "system_summary.csv", list(results.values()))
    return results, groups


def episodes(groups):
    summary = []
    for rho, suffix in ((.5, "cold"), (.8, "cold_r0.800")):
        system = groups[8, rho, .05, 20, "1:12"]
        events = read(ROOT / f"cr_episodes_{suffix}.csv")
        runs = read(ROOT / f"cr_seeds_{suffix}.csv")
        assert len(runs) == 36
        for r in runs:
            original = system[r["method"], int(r["seed"])]
            assert all(r[c] == original[c] for c in ("mean_age", "over5", "attempts_per_slot"))
        means = {}
        for method in METHODS[:3]:
            all_events = [r for r in events if r["method"] == method]
            whole = [r for r in all_events if r["acked"] == "1" and r["left_boundary"] == "0"]
            by_seed = defaultdict(list)
            for r in whole:
                by_seed[int(r["seed"])].append(int(r["observed_cr_slots"]))
            means[method] = [mean(by_seed[s]) for s in range(1, 13)]
            times = [int(e["observed_cr_slots"]) for e in whole]
            cost = {col: mean(int(e[col]) for e in whole) for col in ("idle", "collision", "erasure")}
            assert abs(1 + sum(cost.values()) - mean(times)) < 1e-9
            summary.append(dict(load=rho, method=method, complete=len(times),
                                left=sum(r["left_boundary"] == "1" for r in all_events),
                                unfinished=sum(r["acked"] == "0" for r in all_events),
                                mean_slots=mean(times), p95=nearest_rank(times, .95), **cost))
        diff = np.subtract(means["random"], means["bisect"])
        print("CR paired, load", rho, paired_interval(diff), "wins", sum(diff > 0))
    write(OUT / "cr_summary.csv", summary)
    return summary


def draw(results, cr):
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "axes.unicode_minus": False, "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(10.6, 4.45), layout="constrained")
    loads = [.5, .6, .7, .8]
    rows = [results[8, r, .05, 20, "13:24"] for r in loads]
    for m, label, color in zip(METHODS, LABELS, COLORS):
        ax.plot(loads, [r[m+"_pct"] for r in rows], marker="o", color=color, label=label)
    ax.set(title="四种策略的长期未报告异常", ylabel="AoII > 5 的节点时隙占比（%）", xlabel="负载参数 ρ", xticks=loads, ylim=(0,None))
    ax.legend(frameon=False)
    for m, color, label in (("random", COLORS[0], "原 DELTA 减二分"),
                            ("round_robin", COLORS[3], "全程轮询减二分")):
        mids = np.array([r[m+"_minus_bisect_pp"] for r in rows])
        lo = [r[m+"_lo"] for r in rows]
        hi = [r[m+"_hi"] for r in rows]
        bx.errorbar(loads, mids, yerr=[mids-lo, hi-mids], marker="o",
                    capsize=4, color=color, label=label)
    bx.axhline(0, color="#333333", lw=1)
    bx.set(title="正值表示二分更好", ylabel="配对差值与 95% 区间（百分点）", xlabel="负载参数 ρ", xticks=loads)
    bx.legend(frameon=False)
    fig.suptitle("8 节点，5% 上行擦除，独立复核种子 13–24", fontsize=15, weight="bold")
    for a in (ax, bx):
        a.grid(axis="y", alpha=.2)
    fig.savefig(OUT / "load_comparison.png", dpi=190)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.45), layout="constrained", sharey=True)
    for ax, rho in zip(axes, (.5, .8)):
        data = [r for r in cr if r["load"] == rho]
        bottom = np.zeros(3)
        for key, label, color in (("ack", "成功", "#427D75"), ("idle", "空闲", "#CC9761"),
                                   ("collision", "碰撞", "#66819C"), ("erasure", "单包擦除", "#A85352")):
            vals = np.ones(3) if key == "ack" else np.array([r[key] for r in data])
            ax.bar(LABELS[:3], vals, bottom=bottom, label=label, color=color, width=.63)
            bottom += vals
        for x, value in enumerate(bottom):
            ax.text(x, value+.04, f"{value:.2f}", ha="center")
        ax.set(title=f"负载 ρ = {rho}", ylim=(0,3.35))
        ax.grid(axis="y", alpha=.15)
    axes[0].set_ylabel("每个完整 CR 轮次的平均时隙数")
    axes[1].legend(loc="upper right", ncol=2, fontsize=9, frameon=False)
    fig.suptitle("首次 ACK 的等待花在哪里？", fontsize=15, weight="bold")
    fig.savefig(OUT / "retry_cost.png", dpi=190)
    plt.close(fig)


if __name__ == "__main__":
    results, groups = summarize()
    draw(results, episodes(groups))
    print(f"{len(results)} 组配置，逐种子数据和重传记录已核对。")
