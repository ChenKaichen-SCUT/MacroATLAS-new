"""One deadline-bound SAT4J transport per invocation."""
from hashlib import sha256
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


class Worker:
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
                raise MissingDecision("TIMEOUT","Worker deadline") from err

    def close(self,deadline,abort=False):
        proc=self.worker
        if proc is None: return
        def finish():
            proc.stdin.close()
            if proc.stdout.read(1):
                raise MissingDecision("BACKEND_ERROR","trailing Worker frame")
            code=proc.wait()
            if code:
                raise MissingDecision("BACKEND_ERROR",f"Worker exit {code}")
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

    def launch(self):
        if self.worker is not None: return
        cp=os.pathsep.join(map(str,[ROOT/"target/classes",JAR]))
        with self.log.open("xb") as err:
            self.worker=subprocess.Popen(["java","-Xms512m","-Xmx3g","-Xss16m",
                "-Xlog:class+load=info:file=classes.log","-cp",cp,"ReleaseSolver"],
                cwd=self.log.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)

    def execute(self,header,body,deadline,sent):
        raw=(" ".join(map(str,header))+" "+str(len(body))).encode("ascii")
        def send():
            if time.monotonic_ns()>=deadline:
                raise MissingDecision("TIMEOUT","expired before wire write")
            self.worker.stdin.write(raw+b"\n")
            self.worker.stdin.write(body)
            self.worker.stdin.flush()
            sent()
            return self.worker.stdout.readline().decode("ascii")
        try:
            return frame(self.timed(send,deadline),sha256(raw).hexdigest())
        except (OSError,UnicodeError,ValueError) as error:
            raise MissingDecision("BACKEND_ERROR",error) from error


def frame(line,key):
    if not re.fullmatch(key+r" (?:OK|SAT|UNSAT|TIMEOUT|UNKNOWN|LOAD_CONFLICT) (?:0|[1-9][0-9]*) (?:0|[1-9][0-9]*)(?: -?[1-9][0-9]*)*\n",line):
        raise MissingDecision("BACKEND_ERROR","unmatched or damaged frame")
    _,status,work,index,*bits=line.split()
    if (bool(int(index))!=(status=="LOAD_CONFLICT") or (status!="SAT" and bits)):
        raise MissingDecision("BACKEND_ERROR","response payload")
    return dict(reply=key,status=status,workNs=int(work),index=int(index),assignment=list(map(int,bits)))
