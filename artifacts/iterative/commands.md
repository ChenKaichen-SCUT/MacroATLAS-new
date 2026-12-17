# R6-CORRECTNESS 运行与复现

以下按根因列出运行命令。把本次运行使用的仓库外目录替换成新的空目录，避免覆盖任何记录。路径与依赖见 [environment.txt](environment.txt)。本次使用 Windows Git 导出 zip，解压后在 WSL Ubuntu 运行 Bash。下方用同一 Git 对象的 tar 流重建选择性副本。所有临时文件留在 E 下。保留 Python 断言。历史失败与当前通过分开执行。

## 准备

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export REPO="$PWD" E="$(mktemp -d)"
export WORK="$E/work" KIT="$E/kit" BASE="$E/base"
export T="$REPO/tests/iterative" JAR="$REPO/lib/AlloyMax-1.0.3.jar"
export RECORD="$REPO/artifacts/iterative"
unzip -oq "$T/MacroATLAS-iterative-audit.zip" -d "$KIT"
(cd "$KIT" && sha256sum -c --quiet SHA256SUMS)
python3 -B "$KIT/tools/progress.py" init "$WORK"
release_paths() {
  export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
}
export_version() {
  local rev="$1" out="$2" p
  local -a paths=()
  while IFS= read -r p; do
    if git cat-file -e "$rev:$p" 2>/dev/null; then paths+=("$p"); fi
  done < "$T/paths.txt"
  mkdir "$out"
  git archive "$rev" -- "${paths[@]}" | tar -xf - -C "$out"
}
release_paths
export_version 5f3d225 "$BASE"
~~~

## N、D、P 的两个读入器

N 的基线手写判据退出 1，需核对 [semantics.old](semantics.old) 中的 13 处证据。历史差分、直接 trace 和同字节 JSON 对照分别见 [diff.old](diff.old)、[neg.old](neg.old)。D 的旧测试在 85803a7，P 在 0065367，各自使用该历史提交的脚本。导入路径仅包含当前被检查副本。

~~~bash
(
  cd "$BASE"
  release_paths
  python3 -B "$T/neg.py" "$E/oldneg" --old
  python3 -B "$KIT/R6/check_reader.py" --baseline
  status=0
  python3 -B "$KIT/tools/reader_semantics.py" || status=$?
  test "$status" -eq 1
)
export_version 85803a7 "$E/D"
(cd "$E/D" && release_paths && python3 -B tests/iterative/reading.py "$E/read2" --old)
export_version 0065367 "$E/P"
(cd "$E/P" && release_paths && python3 -B tests/iterative/cross.py --before)
python3 -B "$T/neg.py" "$E/newneg"
python3 -B "$KIT/R6/check_reader.py"
python3 -B "$KIT/tools/reader_semantics.py"
python3 -B "$T/reading.py" "$E/read4"
python3 -B "$T/cross.py"
python3 -B - <<'PY'
import sys, itertools
sys.path.insert(0,"tests/iterative")
from cross import read
v=['F','F + G','not some univ','!some F','some G','no G','all u:set G | true','maxsome F','#univ','~l','(true=>F else G)','true','!in F','notin','none','x0','true = ! false','some univ','univ']
pairs=['=','!=','in','not in','+','&','->','.','<:',':>','>=','and','or','=>','iff',' ']
diff=[]
for args in itertools.product(v,pairs,v):
    x,y=read(' '.join(args))
    if x!=y: diff.append((args,x,y))
print(len(v)**2*len(pairs),len(diff),diff[:10])
assert not diff
PY
~~~

## E、G 的局部数学与受约束微题

只解压局部定律所需的七组微题。已有的 R6 小证书复制到外部供 --mutations 使用。原始运行使用既有 JVM 类并独立编译两个工作者类对照，全部干净构建步骤见 [clean.sh](../../tests/iterative/clean.sh)。从干净检出重建既有 JVM 环境时先执行以下编译。G 的早期批输出为 run，后端计时检查修正后的留存批输出为 latest。复现只需运行留存批。

~~~bash
unzip -oq tests/round6/MacroATLAS-R6-kit.zip 'cases/AliasPair.*' 'cases/AliasPort.*' 'cases/Guard.*' 'cases/Prefix.*' 'cases/Ring.*' 'cases/E0.*' 'cases/ChoiceJson.*' -d "$E/r6"
python3 -B tests/round6/laws.py "$E/r6"
python3 -B "$T/pointwise.py"
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained -Dmaven.test.skip=true compile
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt
javac -cp "$JAR" -d target/classes scripts/ReleaseSolver.java
javac -cp "$JAR" -d "$E/checkjava" scripts/ReleaseSolver.java
sha256sum "$E"/checkjava/ReleaseSolver*.class target/classes/ReleaseSolver*.class
cp -r artifacts/round6/small "$E/old-mutations"
python3 -B tests/round6/decisions.py "$E/r6" "$E/old-mutations" --mutations
python3 -B "$T/mechanisms.py" "$E/latest" "$KIT" "$E/r6"
~~~

## F、T、W、I 的证书、传输与时间

旧测试从相应定位提交运行，T 的旧模式用当前脚本访问参照实现。I 故意将已生成的中间轮拉长至恰好多 1 ns。隔离撤销在临时副本进行。中间测试修订及等价变异见 [harness.md](harness.md)。[transport.new](transport.new) 为第一次清理改动的部分输出，末尾借用对象控制未通过，列入 BORROW，完整复核见 [transport.fixed](transport.fixed)。

~~~bash
export_version ffe68fe "$E/F"
(cd "$E/F" && release_paths && python3 -B tests/iterative/faults.py "$E/prev2" --old)
python3 -B "$T/faults.py" "$E/f3"
(cd "$BASE" && release_paths && python3 -B "$T/transport.py" "$E/oldtransport" "$KIT" --old)
export_version 4159b9f "$E/T"
(cd "$E/T" && release_paths && python3 -B tests/iterative/transport.py "$E/midtransport" "$KIT" --mid)
python3 -B "$T/transport.py" "$E/posttransport2" "$KIT"
export_version ac55598 "$E/W"
(cd "$E/W" && release_paths && python3 -B tests/iterative/duration.py "$E/oldclock" --old)
python3 -B "$T/duration.py" "$E/newclock"
export_version 9ba1c26 "$E/I"
(cd "$E/I" && release_paths && python3 -B tests/iterative/overlap.py "$E/latest" "$E/move1" --old)
python3 -B "$T/overlap.py" "$E/latest" "$E/move2"
python3 -B "$T/reversal.py"
~~~

## 冻结、A、B、C 与交付核验

A 包含逐项人工反查。只运行散列检查无法重现审读动作。首次 A 的证据与旧快照保存在 A1.md、A-clock-probe 和 first/。新 A 通过后才按快照生成 B，复现同一规则所得输入不再是未见过的新挑战。C 的 Java、Python、单项破坏和历史微型模型重放命令逐行记录在 clean.sh。下面读取已交付的只读记录，向新 WORK 写输出。

~~~bash
python3 -B "$T/index.py" "$WORK"
cmp "$WORK/functions.tsv" "$RECORD/functions.tsv"
cmp "$WORK/paths.tsv" "$RECORD/paths.tsv"
REV=$(head -1 "$RECORD/candidate.txt")
test "$(git rev-parse "$REV^{tree}")" = "$(sed -n 2p "$RECORD/candidate.txt")"
KEY=$(python3 -B "$KIT/tools/progress.py" id "$RECORD")
test "$KEY" = "$(tail -1 "$RECORD/candidate.txt")"
grep -v '  KIT/' "$RECORD/checks.list" | sha256sum -c --quiet
grep '  KIT/' "$RECORD/checks.list" | sed 's|  KIT/|  |' | (cd "$KIT" && sha256sum -c --quiet)
python3 -B "$T/challenge.py" "$KEY" "$WORK/B-$KEY" 2>&1 | tee "$WORK/B-$KEY.jsonl"
export_version "$REV" "$E/clean-${KEY:0:8}"
(
  cd "$E/clean-${KEY:0:8}"
  export RUN="$E/C-${KEY:0:8}"
  grep -v '  KIT/' "$RECORD/checks.list" | sha256sum -c --quiet
  bash tests/iterative/clean.sh > "$WORK/C-${KEY:0:8}.log" 2>&1
  grep -v '  KIT/' "$RECORD/checks.list" | sha256sum -c --quiet
)
python3 -B "$KIT/tools/progress.py" check "$RECORD"
(cd "$RECORD" && sha256sum -c --quiet SHA256SUMS)
~~~

归档 [runs.zip](runs.zip) 中 G 为留存的机制批，B-快照号与 C-短标识分别对应两次终审。早期失败证据和破坏副本仅供复核，不得作为正常求解结果使用。时间、临时路径及并列最优具体见证可能不同，按定义比较图、目标、锁、覆盖和拒绝原因。
