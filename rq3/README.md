# MacroATLAS RQ3 执行包

请将本目录整体交给代码大模型，以 `MacroATLAS-RQ3.md` 为执行合同。只做既定的三组消融，不增加数据、求解器或学习调用。请按 G0 至 G6 顺序执行，证明先于副本补丁，冻结先于计时。报告全部结果，包括负结果和证据局限。

## 起步

```bash
sha256sum -c SHA256SUMS
python3 -B verify_plan.py
```

这两条命令只核对附件。取得主文第 1 节的三个冻结快照后，用实际路径执行下列只读检查。

```bash
python3 -B verify_plan.py --source "$SRC_DIR" --rq12 "$R12_DIR" \
  --traces "$ATLAS_DIR/benchmark"
```

`SRC_DIR` 是未改的 MacroATLAS 求解源码根，`R12_DIR` 是含 `rq12/` 的结果提交根，`--traces` 直接指向含 `5to10Traces/` 和 `robot/` 的原始目录。若已保存同字节的 SRC 数据副本，可用 `"$SRC_DIR/datasets/original"`。务必核对实际挂载的原文与软件。

## 文件说明

| 文件 | 含义 |
|---|---|
| `MacroATLAS-RQ3.md` | 主指引，第 3 节为证明义务，第 4–7 节为逐函数实现，第 8–12 节为运行、统计与验收 |
| `plan/tasks.csv` | RQ2 的 623 条原始路径、分组、目标种类及字节摘要。没有历史成绩 |
| `plan/slots.csv` | 1,869 个唯一槽位，三组在每题相邻，各组位置平衡。`arm` 决定挂载，`tool` 恒为 M |
| `plan/pins.json` | 三个固定提交、35 个文件的 Git blob、原始任务表和 JAR 摘要 |
| `plan/rq2-machine.json` | 从 R12 复制的 RQ2 环境记录 |
| `verify_plan.py` | Python 标准库只读检查器。可检查原始清单投影、软件文件、JAR、623 份输入原文和次序 |
| `SHA256SUMS` | 目录文件校验清单，自身除外 |

**本包是实验计划。** 未附学习器、数据原文、预填结果或求解入口。`verify_plan.py` 不联网、不导入被测代码、不启动实验，也不会将“计划正确”当成“实验已经完成”。两份实验补丁及结果应由执行者按主文在独立目录生成。
