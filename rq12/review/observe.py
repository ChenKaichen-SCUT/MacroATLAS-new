from pathlib import Path
import sys,json,hashlib,os
def independently(mode,t,base,prior=None):
    logs=set()
    def record(event,args):
        if event in ('open','import','ctypes.dlopen'):
            logs.add((event,str(args[0]),str(args[1]) if event=='open' else ''))
    sys.addaudithook(record)
    import derive
    if mode=='learning': row,detail=derive.learning(t,base)
    else: row,detail=derive.judgment(t,prior,base)
    detail['reads']=sorted(logs)
    detail['imports']={k:getattr(v,'__file__',None) for k,v in list(sys.modules.items())}
    return dict(row=row,detail=detail)
if __name__=='__main__':
    info=json.load(sys.stdin)
    print(json.dumps(independently(info['mode'],info['t'],Path(info['base']) if info['base'] else None,info['prior']),separators=(',',':')))
