# DELTA 二分重传实验记录

归档日期为 2026 年 11 月 30 日。这里记录每批仿真用了哪些参数、结果存在哪里，以及如何从原始数据复核结论。[最终结果报告](./04-DELTA二分重传最终实验结果.md) 包含全部对照、图表和统计区间。

## 核心结论及数据出处

| 要验证的问题 | 实验结果 | 原始证据 |
|---|---|---|
| 二分是否加快失败后的首次成功？ | 8 节点、负载 0.8、5% 擦除时，原 DELTA 与二分分别经历 11,894 和 14,052 个完整重传轮次。首次 ACK 平均用时从 2.59 降至 1.75 个时隙，第 95 百分位从 7 降至 3。 | [重载逐轮记录](./delta_trials/cr_episodes_cold_r0.800.csv) |
| 哪种等待减少了？ | 同一批重载轮次中，每轮空闲时隙从 1.18 降至 0.29，碰撞时隙从 0.36 略升至 0.41。平均用时缩短主要来自空闲减少。 | [逐轮指标汇总](./delta_trials/final_runs/cr_summary.csv) · [等待分解图](./delta_trials/final_runs/retry_cost.png) |
| 收益能否在新种子上重现？ | 8 节点、负载 0.5、5% 擦除时，长期未报异常占比为原 DELTA 6.60%、二分 2.82%、全程轮询 3.93%。12 个新种子的二分结果均优于原 DELTA，配对平均降幅为 3.79 个百分点，95% 区间为 3.24–4.33。 | [中载复核原始数据](./delta_trials/final_runs/holdout_r0.5.csv) |
| 优势的边界在哪里？ | 同一批新种子上，负载 0.6 时轮询的超阈值占比已低于二分（4.66% 对 5.42%）。负载 0.8 时原 DELTA、二分和轮询分别为 25.39%、14.10%、6.00%。 | [负载 0.6](./delta_trials/final_runs/holdout_r0.6.csv) · [负载 0.8](./delta_trials/final_runs/holdout_r0.8.csv) · [配对差值图](./delta_trials/final_runs/load_comparison.png) |

## 运行批次

每次系统对照和逐轮计时都运行 6,000 个时隙，丢弃前 1,000 个时隙。同一批内各策略共享同种子的潜在到达、信道和接入随机数。系统级四种策略为原概率重传、冲突内逐个重试、冲突内二分和全程轮询。逐轮计时只比较具有冲突解决阶段的前三种策略。

| 批次 | 节点数、负载、上行擦除率与 K | 种子 | 磁盘记录 |
|---|---|---|---|
| 系统基线 | 4、8 节点，负载 0.1、0.5、0.8，擦除率 5%，K = 2.5N | 1–12 | [4 节点](./delta_trials/trials_N4.csv)、[8 节点](./delta_trials/trials_N8.csv)，共 288 行 |
| 规模扩展 | 16 节点，同上三个负载，擦除率 5%，K = 40 | 1–12 | `final_runs/size16_r*.csv`，144 行 |
| 擦除率对照 | 8 节点，负载 0.5、0.8，擦除率 0%、15%，K = 20 | 1–12 | `final_runs/loss*_r*.csv`，192 行 |
| 接入参数对照 | 8 节点，负载 0.5，擦除率 5%，K 取 12、28；K = 20 取自系统基线 | 1–12 | `final_runs/threshold*.csv`，新增 96 行 |
| 独立种子复核 | 8 节点，负载 0.5、0.6、0.7、0.8，擦除率 5%，K = 20 | 13–24 | `final_runs/holdout_r*.csv`，192 行 |
| 中载计时与启动方式 | 8 节点，负载 0.5，擦除率 5%，K = 20。统一初态和作者随机启动两种设置 | 1–12 | [统一初态](./delta_trials/cr_episodes_cold.csv) 22,937 条轮次记录，[随机启动](./delta_trials/cr_episodes_author.csv) 21,642 条，各对应 36 次运行 |
| 重载计时 | 8 节点，负载 0.8，擦除率 5%，K = 20，统一初态 | 1–12 | [逐种子统计](./delta_trials/cr_seeds_cold_r0.800.csv) 36 行，逐轮文件 37,681 条 |

表中 `final_runs/` 位于 `delta_trials/` 下。系统对照共 912 行，汇总为 [19 组配置](./delta_trials/final_runs/system_summary.csv)。计时数据保留跨预热边界及观察结束时未完成的轮次，因此逐轮文件行数大于完整轮次数。计时批次复用系统实验的种子，独立种子复核使用 13–24。

## 统计口径与复核

- **整网的长期未报异常占比**取观察窗内 AoII 严格大于 5 的节点时隙数，除以节点数乘以 5,000。逐种子 CSV 的 `over5` 是比例，汇总表的 `*_pct` 是百分数。
- **单轮的首次 ACK 用时**从触发失败的下一时隙算到收到首次 ACK，含成功时隙。算均值和第 95 百分位时筛选 `left_boundary=0` 且 `acked=1`。每个完整轮次的时隙数等于空闲、碰撞、单包擦除三项之和再加 1。
- **本次落盘核对**读取了系统级原始 CSV 并清点 912 行，按方法和种子重新核对了四档复核负载的超阈值均值。对三份逐轮文件逐行核对时隙计数，并从两个统一初态文件重算完整轮数、平均用时和第 95 百分位，与汇总表一致。

## 复现入口

本机核对环境为 GNU Octave 9.4.0、Python 3.12.10、NumPy 2.5.4、Matplotlib 3.11.2。作者仓库提交为 `813dd2d952e172fff302356cd936e0d20a30a328`。[实验版协议实现](./delta_trials/montecarlo_trial.m) · [系统对照脚本](./delta_trials/run_trials.m) · [逐轮计时脚本](./delta_trials/run_cr_experiment.m)

从项目根目录运行以下命令，可直接用磁盘数据重建最终汇总表和两张图。

```powershell
python delta_trials/summarize_final.py
```

若要从头重跑表中所有批次，按下列次序运行。各实验会重新写入对应的结果文件。

```powershell
$octaveExe = '.\.delta-runtime\octave-9.4.0-w64\mingw64\bin\octave-cli.exe'
& $octaveExe --quiet --eval "addpath('delta_trials'); run_trials(4); run_trials(8)"
& $octaveExe --quiet --eval "addpath('delta_trials'); run_cr_experiment('cold'); run_cr_experiment('author')"
python delta_trials/run_final.py --jobs 2
python delta_trials/analyze_cr.py
python delta_trials/summarize_final.py
```
