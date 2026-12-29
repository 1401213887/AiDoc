"""Offline controls for one Android build. Inputs are synthetic. No executable image needed."""
from pathlib import Path
import struct, json, math
ROOT=Path(__file__).resolve().parent
def word(value):
    return struct.unpack('<I',struct.pack('<f',value))[0]
def counter(initial,admitted):
    return ((initial-admitted+2**31)%2**32)-2**31
def triplet(xyz,counts):
    """Flag a bit-pattern match. A match alone cannot attribute a producer."""
    return any(word(v) for v in xyz) and tuple(map(word,xyz))==tuple(counts)
def lod_cost(level,flags):
    gpu=level['gpu']
    if not flags&0x240:return gpu,0
    a,b,c,d,e,f,g,h=level['streams']
    vertex=(((a+b*c)*d)&0xffffffff)+e*f+g*h
    index=0
    for count,size,wide in level['indices']:
        index+=count if count>=0 else math.trunc(size/(4 if wide else 2))
    index*=4 if level['indices'][0][2] else 2
    return gpu,index+(vertex if flags&512 else 0)
def mesh_part(m):
    levels=m['lods'];n=m['chosen']
    if not 0<=n<=len(levels)<=255:raise ValueError('invalid LOD range')
    costs=[lod_cost(i,m['flags']) for i in levels[len(levels)-n:]]
    gpu=sum(a for a,b in costs)
    cpu=sum(b for a,b in costs)
    extra=max(0,sum(m['reported'])-gpu)
    return [gpu,cpu,extra,gpu+cpu+extra]
def mesh_model(case,hd=False):
    """Start at the listed mesh arrays. Other sets are empty except for supplied subtotals."""
    if hd:return dict(metrics=[0,0,0],listing=None)
    parts=[mesh_part(m) for m in case['meshes']]
    per=[sum(x) for x in zip(*parts)] if parts else [0]*4
    col=sum(sum(i.get('body',[])) for i in case['meshes'])
    skel=sum(sum(row) for row in case['skeletal_tails'])
    lods=sum(m['chosen'] for m in case['meshes'])
    static=per[3]
    before=case['before208']
    memory=skel+static
    total=sum(case['other'])+before+memory+col
    return dict(metrics=[total>>20,memory>>10,lods],listing=sorted((x[-1] for x in parts),reverse=True),
                static=static,gpu=per[0],cpu=per[1],extra=per[2],collision=col,mesh_bytes=memory,total_bytes=total)
def tiny_lod(gpu):
    return dict(gpu=gpu,streams=[4,8,1,100,4,100,4,100],indices=[[100,0,False],[40,0,False]])
def sample():
    return dict(before208=0,other=[0,0,0,0],skeletal_tails=[[4096,8192]],
                meshes=[dict(lods=[tiny_lod(8192),tiny_lod(2048)],chosen=1,flags=0,reported=[4096,0,0,0,0],body=[1000000,0,0,0,0]),
                dict(lods=[tiny_lod(4000),tiny_lod(2000)],chosen=2,flags=512,reported=[5000,0,0,0,0],body=[])])




KEYS=('StaticMeshNum','BatchStaticMeshNum','StaticMeshComponentNum',
      'TotleMemorySize','MeshMemorySize','MeshLODCount')
def order(flags):
    """Call explicitly before first suffix match, normal areas only."""
    if any(t not in [0,1] for t in flags):raise ValueError('expected bOverAllArea 0 or 1')
    return sorted(range(len(flags)),key=flags.__getitem__)
def number(v,maximum=(1<<63)-1):
    if type(v) is not int or not 0<=v<=maximum:raise ValueError('invalid unsigned input')
    return v
def check_mesh(m):
    for key in ('reported','body'):
        if len(m[key])!=5 and not (key=='body' and m[key]==[]):raise ValueError(key)
        for size in m[key]:number(size)
    number(m['chosen'],len(m['lods']))
    number(m['flags'],65535)
    for lod in m['lods']:
        number(lod['gpu'],0xffffffff)
        if len(lod['streams'])!=8 or len(lod['indices']) not in (2,6):raise ValueError('invalid LOD')
        for v in lod['streams']:number(v,0xffffffff)
        for n,sz,wide in lod['indices']:
            if type(n)!=int or not -2**31<=n<2**31 or type(wide)!=bool:raise ValueError('invalid index')
            number(sz,0x7fffffff)
def demand(m):
    """Class 1. Prepared finite inputs at 0x10BB248C. No later cap, forced max or override."""
    t=m['demand']
    def f(x):
        x=struct.unpack('<f',struct.pack('<f',x))[0]
        if not 0<=x<3.4028234663852886e38:raise ValueError('unsupported size')
        return x
    n=len(m['lods'])
    lo=number(t['lo'],n);hi=number(t['hi'],n);floor=number(t['floor'],255)
    if not 1<=lo<=hi<=n<=8:raise ValueError('expected 1..8 levels')
    vals=[f(v['screen']) for v in m['lods']]
    thresholds=[f(vals[-k]*.5) for k in range(1,n+1)]
    scale=f(t['scale'])
    if scale<=0:raise ValueError('scale must be positive')
    def wanted(x):
        return next((k for k in range(lo,hi+1) if thresholds[k-1]>=f(x/scale)),hi)
    if hi<=floor:
        first=second=hi
        cache=number(t['previous61'],255)
    else:
        cache=wanted(f(t['s0']))
        first=max(floor,cache)
        factor=1 if t['unscaled'] else f(t['mult'])
        second=max(floor,wanted(f(f(t['s11'])*factor)))
    size=sum(number(v['gpu'],0xffffffff) for v in m['lods'][-max(first,second):])&0xffffffff
    return dict(perfect61=cache,pair=[first,second],size=size,thresholds=thresholds)
def pair_input(mode,view=False):
    if mode not in (1,2,3):raise ValueError('mode')
    case=generate_input()
    case['metric']='RequiredStaticMeshPool' if view else 'MeshMemorySize'
    case['references']=[9216 if view else 9]*5
    for i,point in enumerate(case['points']):
        snap=point['position']['raw']['mesh_snapshot']
        if i==3:
            snap['components'].pop();snap['assets'].pop('B')
            a=snap['assets']['A'];a.pop('reported');a.pop('chosen')
            a['stream']=dict(flags62=8,min199=1,first200=1)
            a['resource']=dict(base=[0]*5,capacity=2,first200=1,extra12=0,extra2=0,include248=True)
            for lod,screen in zip(a['lods'],[1.,.25]):lod.update(cap412=0,screen=screen)
            a['demand']=dict(lo=1,hi=2,floor=0,previous61=0,s0=.1250000149011612 if mode==2 else .125,
                s11=.25 if mode==3 else .0625,scale=1.,mult=1.,unscaled=False)
        if view:
            point['views']=[dict(raw=dict(mesh_demands=list(snap['assets'].values())))]
            del point['position']
    return case
def verify_pair():
    import dfm_pixel as px
    from PIL import Image
    import numpy as np
    for mode,pred in enumerate([(1,2048,3),(2,10240,10),(1,10240,3)],1):
        for view in (False,True):
            case=pair_input(mode,view)
            ref=ROOT/('pair-'+case['metric']+'-mobile'+str(mode)+'.png')
            item=case['points'][-1]
            if view:a=item['views'][0]['raw']['mesh_demands'][0]
            else:a=item['position']['raw']['mesh_snapshot']['assets']['A']
            d=demand(a)
            assert (d['perfect61'],d['size'])==pred[:2] and d['thresholds']==[.125,.5]
            assert resolve_lods(a)['reported']==[216,0,0,0,3368]
            report,values,_,rgba=px.calculate(case)
            with Image.open(ref) as im:assert np.array_equal(np.asarray(im.convert('RGBA')),rgba)
            assert values[200,208]==pred[1 if view else 2]
            print(mode,case['metric'],d['pair'],report['pixels'][0]['value'],report['pixels'][0]['RGBA'])
    print('PASS 6 paired mesh PNGs, same resource, two distinct consumers.')


def resolve_lods(m):
    """UStaticMesh with valid render data. Resolve raw LODs and the five-part resource report independently."""
    if 'stream' not in m and 'resource' not in m:return m
    v=dict(m)
    levels=m['lods'];total=len(levels)
    if not 0<=total<=255:raise ValueError('invalid LOD count')
    if 'stream' in m:
        if 'chosen' in m:raise ValueError('choose stream or chosen')
        st=m['stream'];flags=number(st['flags62'],255)
        if 'demand' in m and 'perfect61' in st:raise ValueError('conflicting cache values')
        pending=demand(m)['perfect61'] if 'demand' in m else number(st['perfect61'],255)
        minimum=number(st['min199'],total)
        first=number(st['first200'],total)
        n=total-first
        if flags&8:n=pending if not flags&2 and total>minimum and pending else minimum
        if n>total:raise ValueError('selected count exceeds total')
        v['chosen']=n
    if 'resource' in m:
        if 'reported' in m:raise ValueError('choose resource or reported')
        r=m['resource'];first=number(r['first200'],total)
        if 'stream' in m and first!=m['stream']['first200']:raise ValueError('first200 must match')
        vec=[number(t) for t in r['base']]
        if len(vec)!=5 or type(r['include248'])!=bool:raise ValueError('invalid resource input')
        cap=number(r['capacity'])
        if cap<total:raise ValueError('LOD capacity')
        vec[0]+=216+number(r['extra12'])*12+number(r['extra2'])*2
        vec[4]+=cap*8+total*576
        for level in levels[first:]:
            if level.get('aux220') is not None:vec[0]+=560+number(level['aux220'])
            if level.get('has568',False):vec[0]+=120
            # The resource API omits +384 and conditionally includes the last auxiliary index.
            slots=level['indices']
            take=[slots[0]]+slots[2:5]+(slots[5:] if r['include248'] else [])
            _,cost=lod_cost(dict(level,indices=take),512)
            if cost>0x7fffffff:raise ValueError('out of tested signed range')
            vec[4]+=cost+28*number(level['cap412'])
        v['reported']=vec
    return v


def from_snapshot(s):
    """Resolved world and level IDs. One record per component. Only the concrete class tested."""
    if s['platform'] not in ('mobile','hd'):raise ValueError('platform')
    hd=s['platform']=='hd'
    levels={s['persistent_level']}
    for r in s['streaming_levels']:
        if r and r['requested_visible'] and r['loaded_level'] is not None and r['visible']:
            levels.add(r['loaded_level'])
    accepted=[];seen=set();unique={};reasons=[]
    for row in s['components']:
        if row['id'] in seen:raise ValueError('each component identity must be unique')
        seen.add(row['id'])
        key=row['mesh']
        if key is None:why='empty'
        elif row['world']!=s['world']:why='world'
        elif row['level'] not in levels:why='level'
        elif not number(row['flags662'],255)&3:why='loading'
        else:
            accepted.append(row['id'])
            unique[key]=s['assets'][key]
            continue
        reasons.append((row['id'],why))
    grouped=[k for k,m in unique.items() if 'genebatch' in m['name'].lower()]
    if not hd:
        unique={k:resolve_lods(v) for k,v in unique.items()}
        for m in unique.values():check_mesh(m)
        if len(s['other'])!=4:raise ValueError('need four subtotals')
        for value in s['other']+[s['before208']]:number(value)
        for tail in s['skeletal_tails']:
            for v in tail:number(v,0xffffffff)
    raw=mesh_model(dict(s,meshes=list(unique.values())),hd)
    metrics=dict(zip(KEYS,[len(unique),len(grouped),len(accepted)]+raw['metrics']))
    return dict(metrics=metrics,accepted=accepted,rejected=reasons,assets=list(unique),batch=grouped,memory=raw)
def post_capture(i,count,limit,j,m,delta):
    """State 9 only. i has already been incremented."""
    if i<0 or i>=count or (limit>0 and i>=limit):
        return 11 if 0<=j<m else 6
    def f(v):return struct.unpack('<f',struct.pack('<f',v))[0]
    x,y,z=[f(f(v)*f(v)) for v in delta]
    return 1 if f(f(x+y)+z)>f(.0001) else 4
def generate_input():
    st=sample()
    a,b=st.pop('meshes')
    st.update(platform='mobile',world='W',persistent_level='P',streaming_levels=[],skeletal_tails=[],
        assets={'A':dict(a,name='SM_GeneBatch01'),'B':dict(b,name='ROOF')})
    rows=[('A','W','Q',1),('A','X','P',2),('A','W','P',4),(None,'W','P',3),
          ('A','W','P',1),('A','W','P',2),('B','W','P',3)]
    components=[dict(id=i,world=w,level=l,mesh=key,flags662=flags) for i,(key,w,l,flags) in enumerate(rows)]
    def point(x,y,z,n):
        sample=dict(st,components=components[:n])
        if n==4:sample['assets']={}
        return dict(xy=[x,y],z=z,position=dict(raw=dict(mesh_snapshot=sample)))
    return dict(metric='MeshMemorySize',quality=2,palette='mobile',references=[13]*5,
        points=[point(0,0,0,4),point(512,512,0,4),point(100,100,0,4),point(104,100,30,7)],
        inspect=[[208,200],[204,200],[228,220],[229,220]])
def verify():
    from PIL import Image
    import numpy as np,copy,collections,itertools
    import dfm_pixel as px
    assert order([1,0,1,0,1,0,1])==[1,3,5,0,2,4,6]
    for i in (-2147483648,0,1,2,2147483647):assert counter(counter(i,1),5)==counter(i,6)
    x=collections.Counter()
    for dx,limit,n,j,m in itertools.product([-.011,-.01,-.009,0.,.009,.01,.011,1.],[0,1,2],[1,2],[-1,0,1],[0,1,2]):
        x[post_capture(1,n,limit,j,m,[np.float32(100+dx)-np.float32(100),0,0])]+=1
    assert x=={6:192,11:96,1:90,4:54}
    base=json.loads((ROOT/'build-input.json').read_text('utf-8-sig'))
    assert base==generate_input()
    snap=base['points'][-1]['position']['raw']['mesh_snapshot']
    for platform in ('mobile','hd'):
        for flag in range(256):
            s=copy.deepcopy(snap)
            s['platform']=platform
            s['components'][-1]['flags662']=flag
            out=from_snapshot(s)
            assert out['accepted']==([4,5,6] if flag&3 else [4,5])
            assert out['batch']==['A']
            assert list(out['metrics'].values())==([2,1,3] if flag&3 else [1,1,2])+(
                [0,0,0] if platform=='hd' else [0,14,3] if flag&3 else [0,4,1])
    s=copy.deepcopy(snap)
    s['assets']['A']['body'][0]+=1048576
    assert list(from_snapshot(s)['metrics'].values())==[2,1,3,1,14,3]
    for k in KEYS:assert px.rawvalue(k,{'mesh_snapshot':s})==from_snapshot(s)['metrics'][k]
    for invalid in (dict(mesh_snapshot=s,accumulated_bytes=17),dict(mesh_snapshot=s,hd_collect_fresh=True)):
        try:px.rawvalue('MeshMemorySize',invalid)
        except ValueError:pass
        else:raise AssertionError('conflicting paths')
    try:px.rawvalue('SpotLightCastShadowNum',dict(mesh_snapshot=s))
    except ValueError:pass
    else:raise AssertionError('never derive a light count from geometry')
    print('PASS 512 flag and 432 state-9 controls. Six position fields. Conflicts rejected.')
    # The last experiment replays a supplied *recorded word*, never a computed light count.
    controls=json.loads((ROOT/'build-observations.json').read_text('utf8'))
    assert len(controls)==12
    for obs in controls:
        pal,n,name=obs['platform'],obs['assets'],obs['metric']
        case=copy.deepcopy(base)
        case.update(palette=pal,metric=name,references=[obs['budget']]*5)
        for i,p in enumerate(case['points']):
            snap=p['position']['raw']['mesh_snapshot']
            snap['platform']=pal
            if i==3 and n==1:snap['components'].pop()
            if name=='SpotLightCastShadowNum':
                observed=obs['laboratory_words'][i]
                if i==3:assert triplet(p['xy']+[p['z']],observed)==(pal=='hd' or n==1)
                p['views']=[{name:observed[2]}]
        summary,values,rings,rgba=px.calculate(case)
        target=summary['pixels'][0]
        assert target['value']==obs['value'] and target['RGBA']==obs['rgba']
        assert target['index']==205008 and target['ring']==0
        assert summary['pixels'][-1]['value'] is None
        with Image.open(ROOT/obs['png']) as im:
            assert im.size==(1024,1024) and np.array_equal(np.asarray(im.convert('RGBA')),rgba)
        print(pal,n,name,target['value'],target['RGBA'])
    print('PASS 12 complete PNGs. Synthetic first views combined explicitly, then stopped. Light words are not measurements.')
if __name__=='__main__':
    verify()
    verify_pair()

