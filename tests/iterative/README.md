# R6-CORRECTNESS 复现

从仓库根目录在 Linux Bash 执行。使用仓库的 AlloyMax 1.0.3、JDK 21、Maven 3.9、Python 3.14 和 z3-solver 4.14.1。日志、工作目录和全新副本都放在仓库外。保持 Python 断言。测试不依赖原始数据。终审的精确提交和摘要见 artifacts/iterative/ 下的 candidate.txt 与 snapshot.json。历史输入、旧参考和测试命令均按各自版本读取。

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export E=$(mktemp -d)
export KIT="$E/kit" WORK="$E/work" RUN="$E/clean-run"
mkdir "$WORK" "$E/clean"
unzip -oq tests/iterative/MacroATLAS-iterative-audit.zip -d "$KIT"
(cd "$KIT" && sha256sum -c --quiet SHA256SUMS)
REV=$(head -1 artifacts/iterative/candidate.txt)
ID=$(python3 -B "$KIT/tools/progress.py" id artifacts/iterative)
mapfile -t paths < tests/iterative/paths.txt
git archive "$REV" -- "${paths[@]}" | tar -xf - -C "$E/clean"
export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
python3 -B tests/iterative/index.py "$WORK"
python3 -B tests/iterative/reversal.py
python3 -B tests/iterative/pointwise.py
python3 -B tests/iterative/cross.py
unzip -oq tests/round6/MacroATLAS-R6-kit.zip 'cases/AliasPair.*' 'cases/AliasPort.*' 'cases/Guard.*' 'cases/Prefix.*' 'cases/Ring.*' 'cases/E0.*' 'cases/ChoiceJson.*' -d "$E/r6"
python3 -B tests/round6/laws.py "$E/r6"
mkdir -p target/classes
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
python3 -B tests/iterative/mechanisms.py "$E/run" "$KIT" "$E/r6"
python3 -B tests/iterative/overlap.py "$E/run" "$E/mutation"
python3 -B tests/iterative/challenge.py "$ID" "$E/challenges"
(cd "$E/clean" && bash tests/iterative/clean.sh)
python3 -B "$KIT/tools/progress.py" check artifacts/iterative
```

重做历史反例只需另取参照提交的同一路径交集，先在历史根目录重置 PYTHONPATH，再用当前测试文件的绝对路径执行。原始差分脚本附加 --baseline，手写语义基线应退出 1。前置的复现和隔离撤销不作终审挑战。clean.sh 的每个试验都向新目录写入。既有证据与命令见交付台账。历史 PDF 保持原字节，改动只在源稿和证明补充中。
