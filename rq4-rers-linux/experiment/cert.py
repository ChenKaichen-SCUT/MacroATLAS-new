"""External request and native evidence are independent read-only mounts."""
import subprocess as sp,time,json,os,signal
from pathlib import Path
def certificate(d,name='job.trace',source=None):
    f=str(source or d/'input.trace')
    cmd=['bwrap','--unshare-all','--new-session','--die-with-parent','--clearenv','--ro-bind','/usr','/usr','--symlink','usr/lib','/lib',
        '--symlink','usr/lib64','/lib64','--symlink','usr/bin','/bin','--ro-bind','env','/env','--ro-bind','M','/M','--dev','/dev','--proc','/proc',
        '--tmpfs','/tmp','--dir','/verification','--ro-bind',f,'/verification/'+name,'--ro-bind',str(d/'out/native'),'/verification/native',
        '--chdir','/M','--setenv','PATH','/env/bin:/usr/bin','python3','-I','-B','scripts/verify_source_certificate.py',
        '--request','/verification/'+name,'--run','/verification/native','--timeout-ms','180000']
    start=time.monotonic_ns()
    try:
        p=sp.run(cmd,capture_output=True,timeout=180)
        elapsed=time.monotonic_ns()-start
        status='CERT_UNKNOWN' if elapsed>=180000000000 else 'VERIFIED' if p.returncode==0 and json.loads(p.stdout) else 'VERIFY_FAILED'
        return dict(argv=cmd[cmd.index('python3'):],status=status,exit=p.returncode,elapsed_ns=elapsed,stdout=p.stdout.decode(),stderr=p.stderr.decode())
    except sp.TimeoutExpired:return dict(status='CERT_UNKNOWN',elapsed_ns=time.monotonic_ns()-start)
