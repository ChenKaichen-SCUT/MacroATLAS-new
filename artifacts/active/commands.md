# 复现与实际命令

以下路径从仓库根目录解析。附件保持在仓库外，KIT 须指向含 START.txt 的原始解压目录。基线为 2020d48136598adfb323aa082ea6abe2eac589e2。本次使用 Windows 宿主与 WSL Ubuntu，环境见 g0/env，类与 JAR 摘要见 g0/classes 和 C.log。运行 Python 时保留断言，使用系统默认十进制转换保护。不要设置任何 MACROATLAS_* 容量覆盖。目录必须是新路径。

## 一条命令复核交付

~~~bash
export KIT=/mnt/e/MacroATLAS/active-evidence/kit/MacroATLAS-active-search
bash tests/active/run.sh verify "$KIT" /tmp/active-verify-new
~~~

verify 依赖 Bash、Python 3.11 以上和 sha256sum。实际用 Python 3.14.4。它核对 SHA256SUMS、候选源码、两道题与外部附件，重算映射、离线真值、电路、代表、证书及统计，对照外部原始配置。不会启动任何学习或重放。证据包内记录的旧绝对路径只供识别当时调用，复验重建新路径。本次实际入口为 `bash tests/active/run.sh verify "$KIT" "$E/verify-1"`，输出在 verify.log。

如需独立从头复现，使用有基线 Git 对象的干净检出、JDK 21、Maven 3.9.9、可用的 Maven 依赖以及仓库固定 AlloyMax。fresh 会在当前构建目录编译 Java，另建选择性快照做 Maven 复验。它只分派白名单的两道原始题各一次和受约束小例。禁止循环计时。本次按下列阶段实际执行，组装脚本后仅运行 verify，避免再次学习原题。

~~~bash
bash tests/active/run.sh fresh "$KIT" /tmp/active-fresh-new
~~~

## 当次执行轨迹

宿主使用 git status、git rev-parse HEAD、git ls-remote origin refs/heads/main、git archive、git diff --check、git log 和 SHA-256。BASE 来自基线的 tests/iterative/paths.txt 去除 tests/ 路径后另加 g0/allow 中两题。候选归档来自 tests/active/paths.txt。实际环境变量对应下列值。

~~~bash
cd /mnt/e/MacroATLAS/implementation
export REPO=$PWD E=$(realpath ../active-evidence)
export OUT=$E/out BASE=$E/base KIT=$E/kit/MacroATLAS-active-search
d=/home/ckc/.cache/macro-until-OUDHmP
export PATH=$d/mvn/bin:$d/env/bin:$PATH PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
imports(){ export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"; }
imports
~~~

G0 的标量预检和命令如下。未对两题分配旧大模型。

~~~bash
mkdir -p "$OUT"/g0
cd "$BASE"; imports
(cd "$KIT"; sha256sum -c SHA256SUMS) > "$OUT/g0/kit"
sha256sum datasets/original/robot/RAtrace/final21.trace datasets/original/robot/RRtrace/order.trace > "$OUT/g0/allow"
{ mvn -v;java -version;python3 -V;sha256sum lib/*.jar;env |grep MACROATLAS || true; } > "$OUT/g0/env" 2>&1
python3 -B "$KIT/tools/micro.py" > "$OUT/g0/micro"
for t in compare_source catalog_probe check_robot check_hand_graphs; do python3 -B "$KIT/tools/$t.py" "$BASE" > "$OUT/g0/$t"; done
tail -2 "$OUT/g0/compare_source"; cat "$OUT/g0/allow" "$OUT/g0/catalog_probe"
python3 -B - datasets/original/robot/RAtrace/final21.trace datasets/original/robot/RRtrace/order.trace <<'PY' | tee "$OUT/g0/preflight"
import sys,pathlib,json
from release import frontend,domain,search,blocks
for name in sys.argv[1:]:
 f=pathlib.Path(name);d=f.read_bytes();s=frontend.split(d)
 p=frontend.compile_bytes(json.dumps(dict(schema=1,trace=f.name,B=s["B"])).encode(),d)
 a=domain.allocate(p,p["B"])
 print(f,p["n"],p["ops"],p["budget"],len(p["traces"]),a,domain.bound(p,a,'atlas-release',True))
 try:search.capacity(p,a,'macro')
 except search.MissingDecision as e:print(str(e))
 print(p["facts"])
PY
~~~

回到仓库根目录，真实命令按用途整理如下。原始日志及最初失败版本保存在 runs.zip。batch 在已有的开发目录发现结果会直接检查，缺失的用例才求解。对外的 run.sh 入口拒绝复用工作目录。

~~~bash
cd "$REPO"
imports
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
sha256sum target/classes/ReleaseSolver*.class
python3 -B tests/active/truth.py "$KIT"
python3 -B tests/active/attacks.py
python3 -B tests/active/cells.py "$KIT"
python3 -B tests/active/catalogs.py "$BASE"
python3 -B tests/iterative/pointwise.py
python3 -B tests/active/batch.py "$KIT" "$OUT/micro"
python3 -B tests/active/measures.py "$OUT/micro"
python3 -B tests/active/failures.py "$KIT" "$OUT/errors"
python3 -B tests/active/attacks.py "$OUT/micro"
python3 -B tests/active/robots.py "$KIT" "$OUT/robots"
python3 -B tests/active/robots.py "$KIT" "$OUT/robots" "$OUT/robot-recheck"
python3 -B tests/active/scalars.py "$OUT/scalars"
python3 -B tests/active/deadline.py "$OUT"
python3 -B tests/active/registration.py
python3 -B tests/active/index.py "$OUT/reverse.tsv"
~~~

robots/solve-RA.command.json 和 solve-RR.command.json 逐参数记录唯一的两次入口分派、退出码和墙钟时间。robots.log 记录首次核验客户端的 token 类型错误。第二条带 review 路径的命令仅复查。tests/active/robots.py 中的外部调用在求解前写出配置和白名单，求解进程只获得选项、输入与输出路径。两者总时限均为 120000 ms。大域不使用 --exhaustive。

终审每次先冻结 Git 提交和选择性归档。第一、二组 B 分别按当时脚本调用，原目录之后归入 B-initial 和 B-second。修复后最初两组可用最终脚本的 --initial 和 --second 复现。原始失败日志仍在上述两目录中。最终 A、B、C 依次执行。

~~~bash
((cd "$KIT";sha256sum -c --quiet SHA256SUMS)
rev=$(head -1 "$OUT/candidate.txt")
cd "$E/clean-${rev:0:7}"
imports
test ! -e target
sha256sum -c --quiet "$OUT/checks.list"
python3 -B tests/active/index.py "$OUT/reverse-a.tsv"
cmp "$OUT/reverse.tsv" "$OUT/reverse-a.tsv"
(cd "$REPO";sha256sum -c --quiet "$OUT/checks.list")
python3 -B tests/active/truth.py "$KIT"
python3 -B tests/active/cells.py "$KIT" > "$OUT/cells-a"
cmp "$OUT/cells" "$OUT/cells-a"
python3 -B tests/active/catalogs.py "$BASE" > "$OUT/catalogs-a"
cmp "$OUT/catalogs" "$OUT/catalogs-a"
echo "$rev checked source and archive"; wc -l "$OUT/checks.list"

python3 -B tests/active/registration.py
python3 -B - "$OUT" <<'PY'
from pathlib import Path
import sys,json
from audit5.certificate import verify
sys.path.insert(0,"tests/active")
from batch import options
base=Path(sys.argv[1])/"B-initial/B"
for tag in ("alias","empty-lock","conditional","inherit"):
 opt=options(stopRule="classic" if tag=="inherit" else "enhanced")
 v=verify(base/(tag+".json"),base/tag,True,config=opt,timeout_ms=120000)
 assert v==json.loads((base/(tag+".recheck.json")).read_bytes())
 print("old challenge",tag,v["calls"],v["proofLevel"])
PY
) 2>&1 | tee "$OUT/A.log"
cd "$REPO"
imports
rev=$(head -1 "$OUT/candidate.txt")
sha256sum --quiet -c "$OUT/checks.list"
python3 -B tests/active/challenges.py "$rev" "$OUT/B" 2>&1 | tee "$OUT/B.log"
rev=$(head -1 "$OUT/candidate.txt")
export REVIEW="$OUT/C"
cd "$E/clean-${rev:0:7}"
sha256sum --quiet -c "$OUT/checks.list"
bash tests/active/clean.sh >"$OUT/C.log" 2>&1 || { tail -40 "$OUT/C.log";test ! -f "$REVIEW/build.log" || tail -14 "$REVIEW/build.log"; exit 1; }
tail -22 "$OUT/C.log"
sha256sum --quiet -c "$OUT/checks.list"
(cd "$REPO";sha256sum --quiet -c "$OUT/checks.list")
echo "rechecked $rev after C" | tee -a "$OUT/C.log"
cd "$REPO"
imports
python3 -B tests/active/summary.py "$OUT" "$OUT/stats.json"
~~~

tests/active/clean.sh 列出完整构建、两个 Kotlin 入口转发、独立命令行核验和逐模型否定重放。C/offline 记录核验子进程实参和墙钟。失败模拟由 failures.py 和 deadline.py 单独执行。额外早期 late 冒烟的原记录在 initial-smoke，未加入主组计数。

## 英文论文

Windows 下由仓库根目录调用以下命令。输出路径原先不存在。完整稿 17 页，保留旧版目录，模板和参考文献来自 paper-round6。paper-source.zip 含完整合稿源码与编译日志。第 7、8 节为本轮方法与证据，第 9 节列出先前验证。

~~~powershell
python -B paper-active/compose.py "../active-evidence/finalpaper"
Set-Location "../active-evidence/finalpaper"
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
pdftotext -f 14 -l 14 main.pdf -
pdftoppm -scale-to 990 -png -f 14 -l 17 main.pdf check
~~~

此前亦对方法和结果页渲染检查。编译时间与文件路径会影响 PDF 字节。以交付 PDF 哈希和合稿源码为版本依据。
