"""One Alloy transport. One SAT invocation per recorded query."""
from concurrent.futures import ThreadPoolExecutor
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


    def timed(self,job,deadline):
        with ThreadPoolExecutor(1) as pool:
            try:
                seconds=(deadline-time.monotonic_ns())/1e9
                return pool.submit(job).result(timeout=min(max(0,seconds),1e9))
            except TimeoutError as err:
                self.worker.kill()
                raise MissingDecision("TIMEOUT","Alloy deadline") from err

    def close(self,deadline,abort=False):
        proc=self.worker
        if proc is None: return
        def finish():
            proc.stdin.close()
            if proc.stdout.read(1):
                raise MissingDecision("BACKEND_ERROR","trailing Alloy frame")
            code=proc.wait()
            if code:
                raise MissingDecision("BACKEND_ERROR",f"Alloy exit {code}")
        try:
            if not abort: self.timed(finish,deadline)
        finally:
            if proc.poll() is None: proc.kill()
            proc.wait()
            proc.stdout.close()
            if not proc.stdin.closed:
                try: proc.stdin.close()
                except BrokenPipeError: pass
            self.worker=None

    def execute(self,path,deadline,call):
        name=str(path.absolute())
        if "\n" in name or "\r" in name:
            raise MissingDecision("BACKEND_ERROR","unsafe transport path")
        if time.monotonic_ns()>=deadline:
            raise MissingDecision("TIMEOUT","dispatch deadline")
        if self.worker is None:
            cp=os.pathsep.join(map(str,[ROOT/"target/classes",JAR]))
            with Path(self.log).open("xb") as err:
                self.worker=subprocess.Popen(["java","-Xss16m","-Xmx3g","-cp",cp,"ReleaseSolver"],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)

        def exchange():
            self.worker.stdin.write((name+"\n").encode())
            self.worker.stdin.flush()
            return self.worker.stdout.readline().decode("ascii")
        try:
            return frame(self.timed(exchange,deadline),call)
        except (OSError,UnicodeError) as err:
            raise MissingDecision("BACKEND_ERROR",err) from err


def frame(line,call):
    if not re.fullmatch(fr"{call} (?:SAT|UNSAT) [0-9]+ [0-9]+(?: [0-9]+)*\n",line):
        raise MissingDecision("BACKEND_ERROR","missing or malformed Alloy frame")
    _,status,translate,solve,*values=line.split()
    ids=sorted(map(int,values))
    if (ids and (status=="UNSAT" or ids[0]<2)) or len(set(ids))!=len(ids):
        raise MissingDecision("BACKEND_ERROR","invalid Alloy valuation")
    return dict(status=status,translateNs=int(translate),solveNs=int(solve),assignment=ids)
