"""External decision transports. One SAT invocation per recorded query."""
import os
from pathlib import Path
import re
import subprocess
import time

ROOT=Path(__file__).resolve().parents[2]
JAR=ROOT/"lib/AlloyMax-1.0.3.jar"


class MissingDecision(Exception):
    def __init__(self,status,why):
        super().__init__(str(why))
        self.status=status


class Alloy:
    def __init__(self,log):
        self.log=log
        self.worker=None

    def close(self,aborting=False):
        process,self.worker=self.worker,None
        if process is None: return
        try:
            process.stdin.close()
        finally:
            try:
                process.stdout.close()
            finally:
                code=process.wait()
        if code and not aborting:
            raise MissingDecision("BACKEND_ERROR",f"Alloy exit {code}")

    def execute(self,path,deadline):
        if any(k in str(path.absolute()) for k in ("\n","\r")):
            raise MissingDecision("BACKEND_ERROR","line break in Alloy transport path")
        if time.monotonic()>=deadline: raise MissingDecision("TIMEOUT","dispatch deadline")
        if self.worker is None:
            cp=os.pathsep.join(map(str,[ROOT/"target/classes",JAR]))
            with Path(self.log).open("ab") as err:
                self.worker=subprocess.Popen(["java","-Xss16m","-Xmx3g","-cp",cp,"ReleaseSolver"],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,encoding="utf8")
        try:
            self.worker.stdin.write(str(path.absolute())+"\n")
            self.worker.stdin.flush()
            # Use a timed read even on platforms without selectable pipes.
            from concurrent.futures import ThreadPoolExecutor, TimeoutError as ReadTimeout
            with ThreadPoolExecutor(1) as pool:
                task=pool.submit(self.worker.stdout.readline)
                try:
                    line=task.result(timeout=max(0,deadline-time.monotonic()))
                except ReadTimeout:
                    self.worker.kill()
                    raise MissingDecision("TIMEOUT","Alloy decision timed out")
            fields=line.split()
            if not re.fullmatch(r"(?:SAT|UNSAT) [0-9]+ [0-9]+(?: [0-9]+)*\n",line):
                raise MissingDecision("BACKEND_ERROR",line or "solver worker closed")
            ids=sorted(map(int,fields[3:]))
            if ((ids and fields[0]=="UNSAT") or len(set(ids))!=len(ids) or (ids and ids[0]<2)):
                raise MissingDecision("BACKEND_ERROR","invalid Alloy valuation")
            return dict(status=fields[0],translateNs=int(fields[1]),solveNs=int(fields[2]),
                        assignment=ids,session="fresh",frames=[0,0])
        except BaseException:
            self.close(aborting=True)
            raise


class SMT:
    def __init__(self,incremental):
        self.incremental=incremental
        self.solver=None

    def close(self):
        self.solver=None

    def execute(self,path,deadline):
        import z3
        t=time.monotonic_ns()
        text=path.read_text()
        if self.solver is None:
            self.solver=z3.Solver()
        s=self.solver
        try:
            if s.num_scopes() or len(s.assertions()):
                raise MissingDecision("BACKEND_ERROR","contaminated SMT session")
            s.push()
            if s.num_scopes()!=1:
                raise MissingDecision("BACKEND_ERROR","push did not enter one frame")
            # Each complete conjunction is parsed from the actual submitted bytes.
            # Only the empty parent frame can persist.
            assertions=z3.parse_smt2_string(text.removesuffix("(check-sat)\n"))
            s.add(assertions)
            ms=int((deadline-time.monotonic())*1000)
            if ms<=0: raise MissingDecision("TIMEOUT","SMT deadline")
            s.set(timeout=min(ms,2**32-2))
            ready=time.monotonic_ns()
            result=s.check()
            end=time.monotonic_ns()
            if result==z3.unknown:
                why=s.reason_unknown()
                raise MissingDecision("TIMEOUT" if "timeout" in why else "UNKNOWN",why)
            selected=[]
            if result==z3.sat:
                model=s.model()
                for i in re.findall(r"\(declare-fun b(\d+) ",text):
                    if z3.is_true(model.eval(z3.Bool("b"+i),model_completion=True)):
                        selected.append(int(i))
            s.pop()
            if s.num_scopes() or len(s.assertions()):
                raise MissingDecision("BACKEND_ERROR","SMT frame leak")
            return dict(status=str(result).upper(),translateNs=ready-t,solveNs=end-ready,assignment=selected,
                        session="incremental" if self.incremental else "fresh",frames=[0,1,0])
        except BaseException:
            self.close()
            raise
        finally:
            if not self.incremental:
                self.close()
