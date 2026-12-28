"""Only active in the tree CLI. PEP 669 local events leave all function bodies intact."""
import sys,os,time,json
from pathlib import Path
target='/study/S/algorithm_tree_new.py'
directory=Path(os.environ['CAPTURE'])
M=sys.monitoring
tool=M.PROFILER_ID
M.use_tool_id(tool,'rq12 readout')
def record(*v):
    with (directory/'tree-events.jsonl').open('a') as f: print(json.dumps([time.monotonic_ns(),*v]),file=f)
line_reduce=next(n for n,l in enumerate(Path(target).read_text().splitlines(),1) if l.strip()=='cLTL.reduce()')
def enter(code,offset):
    if code.co_filename==target and code.co_name in ('build_solution_tree','check_existence_tree'):
        record('ENTER',code.co_name)
        M.set_local_events(tool,code,M.events.LINE|M.events.PY_RETURN)
    return M.DISABLE
def line(code,number):
    if code.co_name=='build_solution_tree' and number>line_reduce:
        frame=sys._getframe(1)
        if 'cLTL' in frame.f_locals and not (directory/'tree.json').exists():
            try:
                tree=frame.f_locals['cLTL']
                refs={}; entries=[]
                def visit(node):
                    if id(node) not in refs:
                        i=len(entries); refs[id(node)]=i
                        row=[node.label,[]]; entries.append(row)
                        for child in (node.left,node.right):
                            if child is not None: row[1].append(visit(child))
                    return refs[id(node)]
                data=dict(prefix=repr(tree),root=visit(tree),shared=entries,line=number)
                with (directory/'tree.json').open('x') as f:
                    json.dump(data,f); f.flush(); os.fsync(f.fileno())
                record('EXPORTED',number)
            except BaseException as e: record('CAPTURE_ERROR',repr(e))
    return M.DISABLE
def done(code,offset,value): record('RETURN',code.co_name)
def unwind(code,offset,exc):
    if code.co_filename==target and code.co_name in ('build_solution_tree','check_existence_tree'):
        record('UNWIND',code.co_name,repr(exc)[:500])
M.register_callback(tool,M.events.PY_START,enter)
M.register_callback(tool,M.events.LINE,line)
M.register_callback(tool,M.events.PY_RETURN,done)
M.register_callback(tool,M.events.PY_UNWIND,unwind)
M.set_events(tool,M.events.PY_START|M.events.PY_UNWIND)
record('OBSERVER',line_reduce)
