import shutil
from m_history import *
import re
sys.path.insert(0,"M/method")
from release import frontend,domain
packets=load(Path("m-events.json"))
for key,packet in packets.items():
    root=O/'vm/official/runs'/key/'out/native'
    p=frontend.load(root/'input.trace')[2]
    packet.update(normalizedLengths=list(map(lambda w:len(w[2]),domain.normalize(p['traces']))),
                  originalLengths=[len(w[2]) for w in p['traces']])
    runs=load(Path('sessions')/(key+'.json'))
    stats=Path("sessions",key+".stats").read_text().splitlines()
    assert len(runs)==len(packet["events"]) and all(a["matchesPriorProjection"] for a in runs)
    for message,event in zip(runs,packet['events']):
        assert message['seq']==event['message']
        if event['op']=='ASK':
            message['stats']={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',stats[event['call']-1])}
        event['sessionReplay']=message
    print(key,runs[-1]['status'],runs[-1]["stats"].get("conflicts"))
Path('review/m-events.json').write_text(json.dumps(packets,indent=2))
P=Path('review')
kit=Path(os.environ['KIT'])
reg={f.name:sha(f.read_bytes()) for f in kit.rglob('*') if f.is_file()}
reg.update(private='1a56acdaac1653c57a93069ba37f9a68edef4f8fed1068f5adeaa08adfafdd41',
    source='9cbc1c7559093103c01258d271944a9e38209107cf6105f38c781a3addaa7992',
    diagnostic_sha=sha((H/'old-private.json').read_bytes()),publicFiles=len((H/'public-ok').read_text().splitlines()))
for z in ('laws.json','schedule.json','recalc.json','old-products.json','receipt-check.json'):
    shutil.copyfile(H/z,P/z)
    reg[z]=sha((H/z).read_bytes())
assert reg['laws.json']==reg['laws_expected.json']
assert reg['recalc.json']==sha((kit/'regression/recalc.json').read_bytes())
Path('review/g0.json').write_text(json.dumps(reg,indent=2))
diag=Path('review/java.json')
diag.write_text(json.dumps(dict(frontendCount=17,complete16=[Path("front",s+".log").read_text().splitlines() for s in ('full16','A-2-16','AO-2-16')],
  binary=sha(Path("A/bin/Atlas.jar").read_bytes()),classLine=dict(line=712,offset=2111,operand="left",invoke=2118),
  attachment=re.findall(r'Thread attached[^\n]*\((\d+)K\)',Path('attachment.log').read_text())),indent=2))
