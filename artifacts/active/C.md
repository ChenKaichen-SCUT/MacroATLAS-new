# 终审 C 和离线交付检查

原始码快照 5818dc03396d59be41716502132cbb6baad3d3f7。以 tests/active/paths.txt 对应的 git archive 建立全新目录。没有 target，未复制 Python 环境里的项目文件。构建前后对选择的 158 个文件检查摘要，C.log 包括实际载入的模块、类路径依赖摘要和复核结果。

- Maven 的 correctness-constrained 配置编译通过，保留原有编译警告。另从源码编译 ReleaseSolver 并匹配预检时两个类的哈希。本次共生成 306 个 class。完整输出见 runs.zip 的 C/build.log、C/deps.log。
- ExtensionMain 经 ReleaseEntry 实际转发带等号的参数。late 产生 4 个真实 Macro 决定，先 FRESH 后 IMPROVE，得到 [1,2]。独立枚举逐次核对通过。CLIKt 以分离参数转发非法否定输入，返回 INVALID_INPUT，实际调用零，验证等级 source-rejection。
- 对已存两个原题解分别重建外部调用配置、判定电路、见证、局部与全域覆盖。每个任务 6 个模型。附件工具独立验证两个图，核对保留项上界和 8 条边的特例下界。没有重启原题学习。
- 重放所有负模型。RA 的第 1、5、6 次与 RR 的第 1、2、5、6 次均为 UNSAT。C/replay.json 逐项保存案例、编号、模型 SHA-256、决定和计费。summary.py 将集合与实际全部否定模型比较。
- 统一入口 verify 从 runs.zip 解包，在新目录重建外部输入和摘要。verify.log 记录 35 个主组、4 个新挑战、3 个标量用例、入口正例以及两个原题的复验结果。stats.json 重算逐字节相同。未调用原题学习，也没有将重放升级为证明。

构建依赖来自现有 Maven 缓存和仓库中固定 JAR。新建的是选择性源码树，不是从空白操作系统安装全部工具。
