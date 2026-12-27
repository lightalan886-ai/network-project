# 工业物联网联合报警的分布式接入优化

本目录保存课程设计的独立报警与区域报警双场景实验。原论文提出 DELTA，组员在冲突恢复中引入轮转编号和二分重传 BI。本实验在 BI 上增加公共 ACK 共现学习、分组验证、单失败组内二分和多失败组局部轮询，代码中记为 HYBRID。

论文为 Chiariotti 等的 [Distributed Optimization of Age of Incorrect Information with Dynamic Epistemic Logic](https://doi.org/10.1109/INFOCOM55648.2025.11044748)，IEEE INFOCOM 2025。实验沿用图 6、图 7 的两类参数切片，并增加合成区域事件。原图可读点见 [原图对照.csv](原图对照.csv)，其中 paper 为概率。与本次独立报警对比时按 N、rho、method 匹配，取 d=5、visible=1，再将 paper 乘以 100 与主实验表比较。

## 查看实验

下载本目录后可直接用浏览器打开 [双场景报告.html](双场景报告.html)。表中的“新版”对应 HYBRID。V(5) 是槽末错误信息年龄 AoII 严格大于 5 的节点时隙占比，已按百分数记录，越低越好。

| N=20，ρ=0.30 | DELTA-fixed | BI | HYBRID |
|---|---:|---:|---:|
| 独立报警 | 0.718% | 0.378% | 0.378% |
| 区域报警 | 5.974% | 3.193% | 2.297% |

区域报警在该配置下相对 BI 降低约 28.0%，20 个配对种子全部改善。这是整套扩展的收益。区域报警 34 个配置中 27 个均值优于 BI，另外 7 个变差。独立报警 25 个持平、9 个略差。固定五槽扫描和失败组轮询可能增加高负载下的等待时间。

若要单独考察分组方式的影响，见[学习分组与随机均分的补充实验](supplement/README.md)。两种分组使用相同的扫描启用条件。该目录包含 120 次原方案回放、240 次新增对照、复算脚本和六幅插图。

## 文件

- [run.py](run.py) 调度 C# 仿真，读取 thresholds.csv 和 tuning.csv 的配置。PilotEngine.cs 处理逐槽状态，Feedback.cs 实现共现矩阵、分组优化和验证。Replay.cs、Selector.cs 为编译依赖。
- [runs.csv](runs.csv) 包含 17,680 条逐次记录。同一场景、规模、负载、种子的不同方法共享外部报警与信道输入，signature 用于核对。
- [主实验.csv](主实验.csv) 含八种论文对照、BI 和 HYBRID。[消融.csv](消融.csv) 中 LEGACY 改回全网二分，DIRECT 在允许扫描时首次失败即扫描，LEARN 将二分换为概率重传。
- [逐种子.csv](逐种子.csv) 并排记录各方法的 V(5)。[summary.csv](summary.csv) 中 diff_pp 是 HYBRID 减对照的百分点差，low 和 high 为 20 对种子的 95% 配对 t 区间，未校正多重比较。wins 是 HYBRID 严格更低的种子数。
- report.py 从 runs.csv 重建四张统计表，用 page.txt 生成离线报告。仓库版本省去了向上级目录写压缩包的步骤。

## 复现

Windows PowerShell，Python 3.10 或更新版本，仅需标准库。重新仿真还需要 .NET Framework 4.x 的 64 位 C# 编译器。进入仓库根目录后执行以下命令。

```powershell
Set-Location hybrid_trials
python report.py
```

上面的命令使用已有记录重建统计表与报告。若要从头仿真，继续执行以下命令。它们会覆盖本目录的 runs.csv、汇总表和 HTML，建议在单独的工作副本中运行。

```powershell
python run.py
python report.py
```

每种场景固定 N=20 扫描 ρ=0.02～0.60，步长 0.02。固定 ρ=0.50 时 N 取 10、20、30、40、50。交点只算一次。两场景各有 34 个配置、13 个版本、20 个种子（8101～8120）。每次预热 1 万槽，统计 20 万槽，单包擦除率 5%，公共反馈理想。

## 单独检查学习器一致性

```powershell
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /out:check.exe Feedback.cs Replay.cs check.cs.txt
.\check.exe
```

检查在五种节点规模下向各独立学习器输入相同的 1,024 轮样本，逐轮比较组表和启用状态。正式性能仿真共享学习状态，未验证无线设备丢失反馈后的同步。
