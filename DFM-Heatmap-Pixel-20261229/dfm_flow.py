"""Independent checks for packaged map / PSO records. Requires Python 3.9+ and no client."""
from pathlib import Path
from collections import Counter
from itertools import product
import csv, json

ROOT=Path(__file__).resolve().parent/'flow'
TABLES={'flow':320,'flow-apply':384,'flow-lists':48,'flow-trigger':1156,
        'pso-start':308,'pso-end':420,'pso-args':11,'pso-order':66,'literal':27,'callers':22}
COMMANDS=['m.GameModeEnable 0','m.StopAISpawn 1','r.SpringArmTickEnable 0','m.IgnoreLevels AINavData,AIConfig']
PLAYERS=['valid','stale','flagged','absent']
STAGES=[0,1,4,8,16,32,255]
LAYOUTS={'first':['East','North'],'skip':['','','East'],'exhaust':['',''],'none':[],'single':['X']}
OPTIONS=['','East','Area=East','Area=East Valley','ProfileType=3','CaptureGpuMetrics','CaptureGpuMetrics ProfileType=2','CaptureGpuMetrics ProfileType=3','CaptureGpuMetrics ProfileType=4','CaptureGpuMetrics ProfileType=5','CaptureGpuMetrics=0 ProfileType=3']
ORDERS=['first-only','consume-first','last-before-consume']
WORLDS=['/Game/Test/Dam_Iris.umap','/Game/Test/Trial_dAm_iRis_LQ.umap','/Game/Dam_Iris/Forrest.umap','/Game/Test/Forrest.Dam_Iris','Iris_SceneProfile']

def check(valid,where):
    if not valid:raise ValueError(where)

def expect(row,**fields):
    for k,v in fields.items():
        if row.get(k)!=str(v):
            raise ValueError(f"{k} expected {v!r}, found {row.get(k)!r}")

def read(root=ROOT):
    tables={}
    for name,n in TABLES.items():
        with (Path(root)/('s5-'+name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            tables[name]=list(csv.DictReader(f))
        check(len(tables[name])==n,name)
    return tables

def cases(tab,key,points):
    rows=tab[key]
    points=list(points)
    check(len(points)==len(rows),key+' row count')
    return zip(rows,points)

def cmd(a):
    return 2 if a>=1 else 1

def out_for(p):
    return 'player' if p=='valid' else 'engine'

def join(xs):
    return '|'.join(map(str,xs))

def stayed(row):
    expect(row,state=5,cursor=3,counter=2)

def verify(t):
    check(set(t)==set(TABLES),'tables')
    for name,n in TABLES.items():check(len(t[name])==n,name)
    expected=[]
    for i,(r,(entry,kind,world,a,p)) in enumerate(cases(t,'flow',product(['start','finish'],LAYOUTS,[1,0],[-1,0,1,2],PLAYERS)),2):
        off=int(entry=='finish')
        q=LAYOUTS[kind]
        j=next((i for i,x in enumerate(q) if x),len(q))
        name=q[j]if j<len(q) and world else ''
        sink=out_for(p) if name else ('no-more-maps' if j==len(q) else 'no-world')
        texts=['Openworld.ProfileState '+str(cmd(a)),*COMMANDS] if name else ['']*5
        expect(r,entry=entry,layout=kind,world=world,automation=a,player=p,firstTested=off,mapIndex=j+off,
               examined=join(range(off,off+min(j+1,len(q)))),mapName=name,sink=sink,
               flag=int(sink!='no-world' or entry=='finish'),count=5 if name else 0,
               **dict(zip('command gameMode ai arm levels'.split(),texts)))
        stayed(r)
        if name:expected.extend((i,r,hd,other)for hd,other in product([0,1],[0,1]))
    for r,(i,s,hd,other) in cases(t,'flow-apply',expected):
        issued=cmd(int(s['automation']))
        cold=3-issued if other else issued
        kind=cold-1
        expect(r,sourceLine=i,**{k:s[k]for k in 'entry layout automation player sink'.split()},
               hd=hd,emitted=issued,cold=cold,initialKind=kind,route='0>1>2>3>3>4>5',
               staticComponents=0 if kind else 4,components=0 if kind else 2,instances=0 if kind else 20+2*hd,
               locations=1,views=1-kind,repeat=issued,remaining=0,finalKind=kind,state=5,cursor=0,counter=-6,updates=8)
    for r,(a,d,u,o) in cases(t,'flow-lists',product([0,1],[[],['Dam_Iris','Forrest']],[[],['Chosen'],['','Override'],['']],[[],['Old'],['','Old']])):
        q=o+(u if len(u) else d)
        sent=[s for s in q if s]
        expect(r,automation=a,defaults=len(d),explicitCount=len(u),explicit=join(u),priorCount=len(o),
               prior=join(o),mergedCount=len(q),merged=join(q),
               firstIndex=q.index(sent[0]) if sent else len(q),requested=join(sent),finalIndex=len(q),commands=5*len(sent))
    triggers=[(k,0,'iris',['GivenLine'],['Preexisting'],WORLDS[0]) for k in range(256)]
    triggers.extend(product([1,3,2],[0,1],['','I','IRIS','DAM_IRIS','forrest'],[[],[''],['GivenLine']],[[],['Preexisting']],WORLDS))
    for r,(tag,busy,name,lines,q,path) in cases(t,'flow-trigger',triggers):
        stem=Path(path).stem
        eligible=bool(tag in (1,3) and not busy and name and lines)
        index=stem.lower().find(name.lower())
        hit=eligible and index>=0
        requested=q[0] if q and hit else ''
        expect(r,tag=tag,busy=busy,trigger=name,lines=len(lines),profileLines=join(lines),queued=join(q),
               world=path,basename=stem if eligible else '',found=index if eligible else '',
               started=int(hit),requested=requested,sink='player' if requested else 'no-more-maps' if hit else 'none')
    for r,(p,opts,initial) in cases(t,'pso-start',product(PLAYERS,OPTIONS,STAGES)):
        expect(r,player=p,initial=initial,args=opts,sink=out_for(p),first='Openworld.ProfileState 2',
               second='OpenWorld.Profile '+opts,load=0,world=0,stage=32,timers=1,value=32)
        stayed(r)
    for r,(sig,stage,has,source) in cases(t,'pso-end',product(range(-1,14),STAGES,[0,1],['world','owner'])):
        end=sig==-1
        sent=end and has
        expect(r,signal=sig,stage=stage,listener=has,source=source,timers=int(end),
               callback='0x15f80fa4' if end else '',delay='5.0' if end else '',firstDelay='-1.0' if end else '',
               loop='0' if end else '',broadcasts=int(sent),value=stage if sent else '',replayValue=(0 if stage else 32) if sent else '')
        stayed(r)
    for r,(idx,args) in cases(t,'pso-args',enumerate(OPTIONS,1)):
        parts=args.split()
        capture=any(x.split('=')[0]=='CaptureGpuMetrics'for x in parts)
        typ=next((x.split('=')[1]for x in parts if x.startswith('ProfileType=')),None)
        other=(typ if typ in ('3','4','5') else '') if capture else (1 if parts else '')
        expect(r,id=idx,args=args,tokens=len(parts),capture=int(capture),first=2,conditional=other)
    for r,(args,hd,mode) in cases(t,'pso-order',product(t['pso-args'],[0,1],ORDERS)):
        other=args['conditional']
        kind=int(other)-1 if other and mode=='last-before-consume' else 1
        empty=kind==4
        path='0>1>6' if empty else ('0>1>2>3>3>4>8>8>8>5' if kind==2 else '0>1>2>3>3>4>5')
        expect(r,id=args['id'],hd=hd,hypothesis=mode,first=2,conditional=other,kind=kind,route=path,
               locations=int(not empty),views=int(kind not in (1,4)),updates=0 if empty else 8,
               state=6 if empty else 5,cursor=0,counter=-1 if empty else -6)
    bypc={r['instruction']:r['literal']for r in t['literal']}
    for pc,num in [(0x9392d50,2),(0x9392d9c,1),(0x15f82bbc,2)]:
        check(''.join(bypc[hex(pc+i)]for i in (0,8,12))=='Openworld.ProfileState '+str(num),'split command')
    anchors={(r['site'],r['target']) for r in t['callers']}
    for a,b in [('0x1bd98ea0','0x93a83e8'),('0x93a8408','0x9392b4c'),('0x15f80af0','0x15f83170'),
                ('0x15f83294','0x15f80fa4'),('0x15f810b4','0x15f83530'),('0x1bd6b020','0x933ea2c')]:
        check((a,b) in anchors,'reference')
    return dict(flow_rows=len(t['flow']),map_sinks=dict(Counter(x['sink']for x in t['flow'])),
                owner_checks=len(expected),admitted=sum(int(r['updates'])for r in t['flow-apply']),
                trigger_checks=len(triggers),started=sum(int(r['started']) for r in t['flow-trigger']),
                requested=sum(bool(r['requested'])for r in t['flow-trigger']),
                stage_timers=sum(int(r['timers'])for r in t['pso-end']),
                hypotheses=dict(Counter(r['route']for r in t['pso-order'])))
if __name__=='__main__':
    print(json.dumps(verify(read()),ensure_ascii=False,indent=2))
