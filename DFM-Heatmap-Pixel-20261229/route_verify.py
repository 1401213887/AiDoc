"""Recalculate positions, the three pool sums and two full images from the included test data."""
import hashlib,io,json
from pathlib import Path
from PIL import Image
import numpy as np
import dfm_pixel as px
from route_model import predict,sample,quaternion,demo_resources,pool_totals
HERE=Path(__file__).resolve().parent
def check():
    results={}
    normal=sample()
    for hd in [False,True]:
        proc=predict(0,hd,False,4,-1,**normal)
        assert [len(proc['poses']),len(proc['flags']),proc['total']]==([5,18,42] if hd else [8,30,42])
        assert all(abs(sum(v*v for v in quaternion(a))-1)<1e-6 for p,a in proc['poses'])
        if hd:
            assert [p[0] for p,a in proc['poses']]==[0,0,200,400,400]
            assert [a[1] for p,a in proc['poses']]==[0,90,180,0,90]
    assert predict(0,True,True,1,-1,**normal)['total']==12
    assert len(predict(0,False,False,1,2,**normal)['poses'])==6
    assert all(len(predict(i,False,False,1,-1,**normal)['poses'])==n for i,n in enumerate([30,8,2,30,0]))
    assert pool_totals(demo_resources())==((1200,850,911),)*2
    assert pool_totals([(True,0,1,0,[0xffffffff]*16)])==((-1,0,0),(0xffffffff,0,0))
    assert sum(b==352 for b,j in px.stream_offsets.values())==9
    for metric,(scope,t) in px.fields.items():
        off=px.offsets[metric]
        if scope=='视角' and off in px.stream_offsets:
            assert px.rawvalue(metric,{'streaming_assets':demo_resources()})=={120:1200,124:850}.get(off,0)
    for kind,budget,expected in [('mobile',1000,'#9500DAFF'),('hd',2000,'#00FF00FF')]:
        data=json.loads((HERE/('route-'+kind+'.json')).read_text('utf8'))
        assert data['references']==[budget]*5
        assert data['points'][-1]['views'][0]['raw']['streaming_assets']==[list(row)for row in demo_resources()]
        s,v,d,pixels=px.calculate(data)
        encoded=(HERE/('route-'+kind+'.png')).read_bytes()
        recorded=np.asarray(Image.open(io.BytesIO(encoded)).convert('RGBA'))
        assert recorded.shape==(1024,1024,4) and np.array_equal(pixels,recorded)
        assert v[200,208]==1200 and v[200,204]==1200 and v[220,228]==1200 and v[220,229]==-1
        assert d[200,208]==0 and d[200,204]==4 and d[220,228]==20
        assert s['pixels'][0]['RGBA']==expected and s['pixels'][3]['RGBA']=='#00000000'
        results[kind]=[s['pixels'][0],hashlib.sha256(encoded).hexdigest()]
        data['references']=[1000]*5
        assert px.calculate(data)[0]['pixels'][0]['RGBA']==('#FF0000FF' if kind=='hd' else '#9500DAFF')
    # Compare max over only the directions retained by the two sampling steps.
    source=sample()
    source.update(normal=[('East',[(0,0,30),(100,100,30),(104,100,30),(108,100,30),(512,512,30)],[])],regions=['Map_EAST'])
    for hd,step,count,peak,rgba in [(False,1,30,1200,'#9500DAFF'),(False,4,8,1200,'#9500DAFF'),
                                    (True,1,18,1200,'#FF0000FF'),(True,4,5,600,'#00FF00FF')]:
        selected=predict(0,hd,False,step,-1,**source)['poses']
        assert len(selected)==count
        rows={}
        for pos,ang in selected:
            val=(1200 if ang[:2]==(-15,0) else 600) if pos[0]==104 else 100
            rows.setdefault(pos,dict(xy=list(pos[:2]),views=[]))['views'].append(
                dict(raw=dict(streaming_assets=[(True,0,1,1,[val]+[0]*15)])))
        data.update(palette='hd' if hd else 'mobile',points=list(rows.values()))
        pixel=px.calculate(data)[0]['pixels'][0]
        assert (pixel['value'],pixel['RGBA'])==(peak,rgba)
    print('PASS four per-angle sampling controls')
    print('PASS two complete PNGs, sampling and streaming controls')
    print(json.dumps(results,indent=2))
if __name__=='__main__':check()
