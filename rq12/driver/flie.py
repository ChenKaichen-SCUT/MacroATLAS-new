import sys,os,logging,json,socket,inspect,time
from pathlib import Path
sys.path.insert(0,'/study/F')
from utils.Traces import ExperimentTraces
from solverRuns import run_solver
from formulaBuilder.satQuerying import get_models

log=Path(os.environ['CAPTURE'])
t=ExperimentTraces()
with open(sys.argv[1]) as f: t.readTracesFromStream(f)
bound=2**t.depthOfSolution+t.numVariables
streaming='STREAM_FD' in os.environ
if streaming:
    channel=socket.socket(fileno=int(os.environ['STREAM_FD']))
    src=inspect.getsourcefile(get_models)
    class Output(logging.Handler):
        def emit(self,record):
            if record.pathname!=src or record.funcName!='get_models' or record.levelno!=logging.INFO: return
            phrase='normalized formula '
            s=record.getMessage()
            if s.startswith(phrase):
                channel.sendall((s[len(phrase):]+'\n').encode('utf8'))
                if channel.recv(1)!=b'.': raise RuntimeError('observer disconnected')
    logging.getLogger().addHandler(Output())
    logging.getLogger().setLevel(logging.INFO)
    print('handler installed',src,flush=True)
    output=run_solver(finalDepth=bound,traces=t,maxNumOfFormulas=float('inf'))
else:
    output=run_solver(finalDepth=bound,traces=t)
results,elapsed=output
data=dict(count=len(results),bound=bound,seconds=elapsed,results=[] if streaming else [repr(f) for f in results])
with (log/'returned.json').open('x') as f:
    json.dump(data,f); f.flush(); os.fsync(f.fileno())
print('output_ns',int(time.monotonic()*1e9),flush=True)
