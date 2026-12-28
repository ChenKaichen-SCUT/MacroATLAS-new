from pathlib import Path
import json,hashlib,platform
p=Path(__file__).resolve().parents[1]
sources=json.loads((p/'plan/sources.json').read_text())
def save(name,x):
    (p/'protocol'/name).write_bytes((json.dumps(x,indent=2,ensure_ascii=False)+'\n').encode())
def share(k,**kw):
    s=sources[k]
    return dict(**s,base='https://github.com/'+s['repo']+'/tree/'+s['commit'],**kw)
commands=dict(
  M=['python3','-B','scripts/solve_extensions.py','--request','/input/original.trace','--timeout-ms','180000','--output','/out/native'],
  A=['java','-Djava.library.path=./lib','-cp','bin/Atlas.jar','cmu.s3d.ltl.app.CLIKt','-f','/input/original.trace','-s','OpenWBOWeighted','-T','180'],
  F=['/opt/f/bin/python3','-B','/observer/flie.py','/input/flie.trace'],
  S=['python3','main.py','-i','/input/sketch.trace','-s','<plan.sketch>'],
  Z=['/opt/z/bin/python','-B','/oracle/judge.py'])
save('commands.json',commands)
save('versions.json',dict(
 paper=dict(url='https://eskang.github.io/assets/papers/icse25-atlas.pdf',location='VIII, VIII-A and Table I, pp. 9–11',
   scope='4 cores, 3.8 GHz, Linux, 8 GB, 180 s. OpenWBO, Flie SAT and enumeration for constrained, one LTLSketcher run on given template, expected hit accounting.'),
 M=share('m',build='sh scripts/build.sh',entry=commands['M'],sources=['Dockerfile','scripts/build.sh','scripts/solve_extensions.py','method/release/search.py:486–534','method/release/backends.py','spec/single/contract.md','spec/single/closure.md'],decision='published final scope and SAT4J, same raw input, default proof output'),
 A=share('a',entry=commands['A'],release='https://github.com/cmu-soda/ATLAS/releases/download/v1.0.2/Atlas.jar',
   deposit='https://zenodo.org/records/14578202',archive_md5='d60fecbcdf54d47a9c00a791865365bd',
   jar_sha256='0a019dadb01163c83d2fe2dfec35776cbd52e6a3c2b1ddae4528a409fe853372',
   sources=['README.md:182','src/main/kotlin/cmu/s3d/ltl/app/CLI.kt:23,36,56,102–145','src/main/kotlin/cmu/s3d/ltl/learning/LTLLearningSolution.kt:41,71','Atlas.jar/OSGI-OPT/src/kodkod/engine/satlab/SATFactory.java and ExternalMaxSolver.java'],
   decision='README benchmark sets OpenWBOWeighted instead of CLI fallback SAT4JMax. Default incremental scopes. No -e, no -A. Authored child heap flags unchanged. JDK 21 within documented Java >=8.'),
 F=share('f',entry=commands['F'],sources=['README.md:9','requirements.txt','utils/Traces.py:247','measureSolvingTime.py:61,69','solverRuns.py:12','formulaBuilder/satQuerying.py:14,27'],
   decision='Python 3.6.15, exact locked dependencies. finalDepth=2**depthOfSolution+numVariables. Keywords avoid positional Queue in step. Plain default one, constrained maxNumOfFormulas=float("inf") and external expected matching. One native call, startValue=step=1, default DagSATEncoding.',
   limitation='ATLAS deposit lists no original Flie enumeration driver. The unlimited argument and output adapter reconstruct the prescribed protocol. Historical private driver identity is unknown.'),
 S=share('l',entry=commands['S'],sources=['main.py:31–34,46,74','global_variables.py:2–9','sample.py:182','algorithm_tree_new.py:13,853',*sources['sketch_sources']],
   decision='Published default tree, maximumSize 30, build_solution True, suffix and bmc false, original printing and reduce_sample. Unpinned packages frozen once.',
   limitation='Sketch sources and single run are specified. All private historical switches and dependency versions are unknown.'),
 Z=dict(entry=commands['Z'],source='MacroATLAS-RQ1-RQ2.md §§5–7',environment='Python 3.12.3, Lark 1.3.1, z3-solver 4.14.1.0, isolated /opt/z',decision='Single standard Solver.check with remaining timeout. No replay.'),
 binding='native.sha256, dependencies.sha256, image.sha256, frozen.sha256'))
save('machine.json',dict(guest='Ubuntu 24.04.5 LTS Linux 7.0.0-56-generic x86_64',cpu='Intel Core i7-13700F',vcpus=4,affinity=[0,2,4,6],
 allocated_MiB=8192,preflight_memtotal_kib=8126412,swap=False,guest_mhz=2111.998,target_mhz=3800,frequency='reported guest nominal frequency, physical turbo and contention uncontrolled',
 host=platform.platform(),virtualization='KVM, QEMU 10.2.1 under WSL2 Docker Desktop, no guest network, one guest, no private limits',
 ubuntu_image='ubuntu:24.04',linux_host_image='ubuntu:26.04',flie_image='python:3.6.15-slim-buster',jvm='OpenJDK 21.0.13.1',python='3.12.3 (F 3.6.15)',
 raw_runtime_capture='ledger/session/<boot_id>.json',deadline_ns=180000000000,clock='time.monotonic_ns()',deviations=['CPU nominal 2.112 GHz vs 3.8 GHz target','virtualization and observation overhead','private historical environments not specified']))
