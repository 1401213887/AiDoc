"""Offline cross-check for empty views, sample geometry and compatible budgets."""
from pathlib import Path
import csv,json,collections,copy,hashlib
import numpy as np
from PIL import Image
import dfm_pixel as px
from dfm_report import single_view
p=Path(__file__).resolve().parent
def get(f):
 with (p/('DFM-'+f+'.csv')).open(encoding='utf-8-sig') as fp:return list(csv.DictReader(fp))
m,w=map(get,['metrics','weights'])
view={r['指标']:r for r in m if r['层级']=='视角'}
assert len(view)==84 and len(w)==len({r['指标'] for r in w})==18
for row in w:
 v=view[row['指标']]
 assert v['相对偏移']==row['视角偏移'] and v['按名读出']==row['按名读出'] and not v['采集写入证据']
assert collections.Counter(view[r['指标']]['单条视角构造时'] for r in w)=={'保留原存储':10,'清零':8}
assert sum(not r['采集写入证据'] for r in view.values())==72
assert sum(not r['采集写入证据'] for r in m)==92
log=(p/'validity.log').read_text('utf-8-sig')
assert single_view({'DetailInfos':[]})=={}
for kind in ('mobile','hd'):
 assert f'empty views {kind} 84 all zero and green 1681 transparent 2415' in log
 for name in view:
  a=px.getvalue({'views':[]},name)
  assert a==0 and px.palette([a],10,kind)[0].tobytes()==bytes([0,255,0,255])
data=json.loads((p/'relay-collision.json').read_text(encoding='utf-8-sig'))
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()
def replay():
 outputs={}
 for mode,expect in [('full',(0,712,1297)),('absent',(0,1681,0)),('empty',(712,1297,0)),('zero',(712,1297,0))]:
  s=copy.deepcopy(data['cases'][0]['input'])
  if mode=='absent':s['points'].pop()
  if mode=='empty':s['points'][-1]['views']=[]
  if mode=='zero':s['points'][-1]['views']=[{'Memory':0}]
  _,v,d,rgba=px.calculate(s)
  numbers=tuple(int((rgba==list(bytes.fromhex(k))).all(axis=2).sum()) for k in ['00ff00ff','ff0000ff','9500daff'])
  assert numbers==expect and sum(numbers)==(d>=0).sum()
  assert v[200,208]==dict(full=2.5,absent=2.25,empty=0,zero=0)[mode]*2**30
  outputs[mode]=(digest(v),digest(rgba))
  hits=[l.split()[-1] for l in log.splitlines() if l.startswith(mode+' stop at ')]
  assert hits and len(set(hits))==1
  print(mode,numbers,outputs[mode][1])
 assert outputs['empty']==outputs['zero'] and len(set(outputs.values()))==3
 assert 'OK real state 1 update to 2' in log
 assert len(set(l.split()[-1] for l in log.splitlines() if l.startswith(('zero stop at ','empty stop at '))))==1
replay()

views = [1500000]*6+[1900000]
measured=[]
for label,xs in [('sparse',[100,150,200,250,300,350,400]),('green cluster',[100,101,102,103,104,105,400]),('yellow side',[100,150,200,250,300,350,351])]:
 points=[{'xy':[0,0]},{'xy':[512,512]}]+[{'xy':[x,100],'views':[{'raw':{'status':f'Name: sample\nVmRSS:\t  {mem} kB\n'}}]}for x,mem in zip(xs,views)]
 case=dict(metric="Memory",palette="mobile",quality=2,references=[2**31]*5,points=points)
 s,vs,ring,rgba=px.calculate(case)
 green=(rgba==[0,255,0,255]).all(axis=2)
 yellow=(rgba==[255,255,0,255]).all(axis=2)
 assert np.array_equal(green|yellow,ring>=0)
 print(label,dict(direct=s['source_pixels'],direct_green=int(green[ring==0].sum()),filled=s['filled'],colored=int((ring>=0).sum()),green=int(green.sum()),yellow=int(yellow.sum()),greenpct=round(100*green.sum()/(ring>=0).sum(),5)))
 pts=np.array(xs)*2
 dist=np.maximum(np.abs(np.arange(180,221)[:,None,None]-200),np.abs(np.arange(100,850)[None,:,None]-pts[None,None,:]))
 expgreen=(dist.min(axis=2)<=20)&(dist[:,:,6]>dist.min(axis=2))
 assert np.array_equal(expgreen,green[180:221,100:850]) and expgreen.sum()==green.sum()

 measured.append((int(green.sum()),int((ring>=0).sum())))
assert measured==[(10086,11767),(2091,3772),(8886,10168)]
constraints=[]
for obj,name in zip(data['cases'], ['Memory-native-lab.png','Memory-second-low.png']):
 s,v,d,img=px.calculate(obj['input'])
 img0=np.array(Image.open(p/name).convert('RGBA'))
 assert np.array_equal(img0,img)
 for xy in [(200,200),(208,200)]:
  x,y=xy
  obs=img0[y,x].tobytes().hex()
  print(name,xy,v[y,x]/2**30,obs)
  lo,hi,col=next(t for t in px.bands['mobile'] if t[2]==obs[:6])
  constraints.append((v[y,x],lo,hi if hi!=100 else np.inf))
def floatof(i):return np.array(i,dtype='u4').view('f4')[()]
def first(pred,l=1,h=0x7f7fffff):
 while l<h:
  mid=(l+h)//2
  if pred(floatof(mid)):h=mid
  else:l=mid+1
 return l
with np.errstate(over='ignore'):
 start=max(first(lambda r:v/r<np.float32(hi)) for v,lo,hi in constraints)
 end=min(first(lambda r:v/r<np.float32(lo)) for v,lo,hi in constraints)-1
 print('range',start,end,end-start+1)
 for i in [start-1,start,end,end+1]:
  ref=floatof(i)
  print(i,float(ref),float(ref)/2**30,[(float(v/ref),str(px.palette(np.array([v]),ref)[0][0].tobytes().hex()))for v,_,_ in constraints])
 for i in [start-1,start,end,end+1]:
  ok=[]
  for obj,name in zip(data['cases'], ['Memory-native-lab.png','Memory-second-low.png']):
   case=obj['input']
   case['references'][2]=float(floatof(i))
   _,_,_,img=px.calculate(case)
   img0=np.array(Image.open(p/name).convert('RGBA'))
   ok.append(int((img0!=img).any(axis=2).sum()))
  print('diff',i,ok)
  assert (ok==[0,0])==(start<=i<=end)

 assert (float(floatof(start)),float(floatof(end)),end-start+1)==(2013266048.,2236962048.,1398101)
print('OK all controls. Lab observations only. No inference of the official threshold rule.')

