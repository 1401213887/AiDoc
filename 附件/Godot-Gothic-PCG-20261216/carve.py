"""Pointed Gothic bay. Metres, Y up. Run with Python 3 and NumPy."""
import json, math, struct, random, sys
from pathlib import Path
import numpy as np
from math import sin, cos, pi, sqrt, acos
ROOT=Path(__file__).resolve().parent
cfg=json.loads((ROOT/'bay.json').read_text('utf-8-sig'))
W=cfg['opening_m']
H=cfg['apex_m']
T=cfg['pier_m']
J=cfg['joint_m']
q=cfg['voussoirs_per_half']
spring=H-W*sqrt(3)/2
assert W>1 and spring>2.4 and T>=.95 and .003<=J<=.028 and 5<=q<=32
def glb(name, parts):
    blob=bytearray()
    doc={'asset':{'version':'2.0','generator':'Ashen Pass | voussoir compiler'},'scene':0,'scenes':[{'nodes':[]}],'nodes':[],'meshes':[],'bufferViews':[],'accessors':[]}
    def acc(data,typ,c,limit=False):
        b=data.tobytes()
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=len(b),target=34963 if c==5125 else 34962))
        blob.extend(b)
        desc=dict(bufferView=len(doc['bufferViews'])-1,componentType=c,count=len(data),type=typ)
        if limit: desc.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        doc['accessors'].append(desc)
        return len(doc['accessors'])-1
    total=0
    for part, (P,F,C) in parts.items():
        P=np.asarray(P,dtype='<f4')
        F=np.asarray(F,dtype='<u4')
        C=np.asarray(C,dtype='<f4')
        A,B,D=P[F].transpose(1,0,2)
        normal=np.cross(B-A,D-A)
        length=np.linalg.norm(normal,axis=1)
        assert np.isfinite(P).all() and (length>1e-10).all(), part
        normal/=length[:,None]**.44
        N=np.zeros_like(P)
        for j in range(3):np.add.at(N,F[:,j],normal)
        norm=np.linalg.norm(N,axis=1)
        assert norm.min()>1e-6,part
        N/=norm[:,None]
        edges=np.sort(np.vstack((F[:,[0,1]],F[:,[1,2]],F[:,[2,0]])),axis=1)
        _,cnt=np.unique(edges,axis=0,return_counts=True)
        assert np.all(cnt==2), 'open edge in '+part
        if name=='mass':
            P=P[F.flatten()]
            C=C[F.flatten()]
            N=np.repeat(normal/np.linalg.norm(normal,axis=1)[:,None],3,axis=0)
            F=np.arange(len(P),dtype='<u4').reshape(-1,3)
        k=len(doc['nodes'])
        doc['nodes'].append(dict(name=part,mesh=k))
        doc['scenes'][0]['nodes'].append(k)
        attr=dict(POSITION=acc(P,'VEC3',5126,True),NORMAL=acc(N,'VEC3',5126),COLOR_0=acc(C,'VEC3',5126))
        doc['meshes'].append(dict(name=part,primitives=[dict(attributes=attr,indices=acc(F.flatten(),'SCALAR',5125))]))
        total+=len(F)
        print(part,len(F),'tris')
    doc['buffers']=[dict(byteLength=len(blob))]
    js=json.dumps(doc,separators=(',',':')).encode()
    js+=b' '*(-len(js)%4)
    data=struct.pack('<4s4I',b'glTF',2,28+len(js)+len(blob),len(js),0x4e4f534a)+js+struct.pack('<II',len(blob),0x004e4942)+blob
    (ROOT/(name+'.glb')).write_bytes(data)
    print(name,total,'triangles',len(data),'bytes')
    return total

def build(high,mid=False):
    rng=random.Random(cfg['seed'])
    parts={}
    def solid(key,rings,tint=1.0):
        P,F,C=parts.setdefault(key,([],[],[]))
        m,n=len(rings),len(rings[0])
        p=[v[:3] for ring in rings for v in ring]
        b=[v[3]*tint for ring in rings for v in ring]
        faces=[]
        for i in range(m-1):
            for j in range(n):
                a=i*n+j;d=i*n+(j+1)%n
                faces.extend([(a,d,a+n),(a+n,d,d+n)])
        for end in (0,1):
            base=end*(m-1)*n
            center=tuple(sum(p[base+k][j] for k in range(n))/n for j in range(3))
            idx=len(p);p.append(center)
            b.append(.45*tint)
            for j in range(n):
                a=base+j;d=base+(j+1)%n
                faces.append((idx,a,d) if end else (idx,d,a))
        a,c,d=np.array(p)[np.array(faces)].transpose(1,0,2)
        flip=(np.cross(c-a,d-a)*a).sum()<0
        start=len(P)
        P.extend(p)
        C.extend((min(.99,val*.83),min(.99,val*.77),min(.99,val*.65)) for val in b)
        F.extend((start+a,start+(d if flip else c),start+(c if flip else d)) for a,c,d in faces)

    # Each ring is shared at the tangent transition. The radial profile meets the centreline exactly.
    def point(s,u,v,z,arch):
        if not arch:return (s*(W*.5+u),v,z)
        r=W+u
        a=v*acos((W*.5)/r)
        return (s*(r*cos(a)-W*.5),spring+r*sin(a),z)
    simple=[(0,.5,1),(1,.5,1)]
    stone=[(0,.438,.57),(.012,.468,.88),(.04,.495,1),(.13,.504,1),(.43,.5,.93),(.69,.508,.99),(.92,.497,1),(.971,.483,.95),(1.,.453,.62)]
    wave=[(0,.44,.63),(.015,.469,.88),(.041,.50,1.),(.09,.51,.94),(.105,.545,.84),(.119,.57,1.),(.155,.575,.93),(.176,.531,.66),(.21,.514,.56),(.243,.555,.73),(.266,.627,1.),(.29,.654,1.14),(.335,.666,1.08),(.37,.646,1.),(.4,.587,.74),(.421,.537,.46),(.446,.54,.57),(.457,.585,.9),(.48,.605,1.),(.60,.606,1.03),(.628,.586,.81),(.64,.542,.61),(.67,.532,.63),(.692,.565,.91),(.73,.622,1.02),(.765,.635,1.12),(.80,.614,1.),(.835,.551,.67),(.856,.52,.62),(.89,.516,.8),(.919,.557,1.05),(.956,.558,1.08),(.983,.53,.97),(1,.477,.63)]

    def block(s,lo,hi,arch=False,fac=1.,width=1.,style=None,off=0.,key='Piers'):
        prof=style or (wave if arch else stone)
        if not high:prof=simple
        if mid:prof=[prof[i] for i in ([0,2,5,8,11,14,16,19,21,25,29,31,33] if arch else [0,2,4,6,8])]
        p1=[(u,z,c) for u,z,c in prof]+[(u,-z,c) for u,z,c in reversed(prof)]
        rings=[]
        scale=W*pi/3 if arch else 1.
        gap=J*.5 if high else 0
        lo+=gap/scale;hi-=gap/scale
        bevel=min(.015,(hi-lo)*scale*.16)
        edge=bevel/((hi-lo)*scale)
        shift=rng.uniform(-.009,.009) if high else 0.
        tint=rng.uniform(.75,1.06) if high else 1.
        steps=[(0,1),(.33*edge,.44),(edge,.06),(.30,0),(.60,0),(1-edge,.05),(1-.33*edge,.44),(1,1)] if high else [(i/13,0) for i in range(14)] if arch else [(0,0),(1,0)]
        if mid:steps=[steps[j] for j in (0,2,5,7)]
        for t,c in steps:
            ring=[]
            for u,z,a in p1:
                w=off+(u-.5)*(T*width-bevel*c*2)+T/2
                f=1 if z>0 else -1
                chip=rng.random()**8*.029*c if high else 0
                zz=z*fac+shift-f*(c*bevel+chip)
                if high:zz+=rng.uniform(-.0025,.0025)
                ring.append((*point(s,w,lo+(hi-lo)*t,zz,arch),a*(1-.49*c)))
            rings.append(ring)
        solid(key,rings,tint)
    def lathe(key,x,z,seq,n=24,flutes=0,tint=.92):
        if mid:
            n=16 if flutes else 12; flutes=0
            if len(seq)>5:seq=seq[::2]+([seq[-1]] if len(seq)%2==0 else [])
        rings=[]
        for y,r in seq:
            ring=[]
            for j in range(n):
                a=2*pi*j/n
                groove=1 if not flutes else .95+.05*cos(flutes*a)
                ring.append((x+r*cos(a)*groove,y,z+r*sin(a)*groove,.87*groove**4))
            rings.append(ring)
        solid(key,rings,tint)
    def flower(x,y,z,sz,f,petals):
        if mid:return
        rings=[]
        for r,d,v in [(.96,-.026,.54),(1.,.001,.83),(.93,.018,1.),(.75,.023,.87),(.49,.036,.65),(.32,.031,.58),(.26,.046,.9),(.17,.054,1.)]:
            ring=[]
            for j in range(36):
                a=j*pi/18
                k=.82+.18*cos(a*petals)
                ring.append((x+cos(a)*r*k*sz,y+sin(a)*r*k*sz,z+f*(d+(.024*(k-.72) if r>.3 else 0)),v*k))
            rings.append(ring)
        solid('Rosettes',rings,1.08)
    for s in (-1,1):
        if not high:
            block(s,0,spring);block(s,0,1,True,key='Arch')
            continue
        for arch in (False,True):
            # A recessed bed of mortar closes the gaps, including the apex and the spring line.
            levels=[i/26 for i in range(27)] if arch else [0,spring]
            solid('Mortar',[[(*point(s,u,v,z,arch),.37) for u,z in [(.037,.403),(T-.037,.403),(T-.037,-.403),(.037,-.403)]] for v in levels],.67)
        for i in range(q):
            block(s,i/q,(i+1)/q,True,fac=1. if i<q-1 else 1.09,key='Arch')
            for f in [-1,1]:
                x,y,z=point(s,T*.54,(i+.5)/q,f*(.606 if i<q-1 else .66),True)
                flower(x,y,z,.074,f,6)
        for y0,y1,w,d in [(0,.22,1.19,1.42),(.22,.31,1.14,1.38),(.31,.5,1.08,1.20),(.5,.625,1.06,1.16)]:
            block(s,y0,y1,fac=d,width=w)
        for i in range(14):
            block(s,.625+(spring-1.155)*i/14,.625+(spring-1.155)*(i+1)/14)
        for y0,y1,w,d in [(-.53,-.405,1.09,1.25),(-.405,-.21,1.16,1.46),(-.21,-.128,1.21,1.54),(-.128,0,1.25,1.59)]:
            block(s,spring+y0,spring+y1,fac=d,width=w)
        for f in (-1,1):
            for j,u in enumerate([.145,.335,.54,.75,.911]):
                x=s*(W*.5+T*u)
                r=[.101,.113,.154,.117,.079][j]*T/1.16
                z=f*[.536,.586,.636,.572,.528][j]
                def course(arr,offset=0.,fac=1.,n=24,flutes=0):
                    lathe('Mouldings',x,z,[(y+offset,rad*r*fac) for y,rad in arr],n,flutes)
                course([(.32,1.44),(.48,1.44),(.51,1.37),(.531,1.24),(.549,1.19),(.58,1.23),(.61,1.3),(.636,1.35),(.668,1.32),(.686,1.17),(.731,1.02),(.756,.99),(.775,1.13),(.81,1.16),(.84,1.1),(.85,.97)])
                bottom=.85;top=spring-.82
                for k in range(4):
                    y0=bottom+(top-bottom)*k/4;y1=bottom+(top-bottom)*(k+1)/4
                    course([(y0,.90),(y0+.012,1.),(y1-.019,1.),(y1-.008,.90)],n=40,flutes=10)
                course([(-.83,1.02),(-.808,1.17),(-.77,1.17),(-.752,1.02),(-.71,1.04),(-.62,1.28),(-.574,1.39),(-.55,1.37),(-.528,1.51),(-.49,1.53),(-.476,1.39)],spring)
                flower(x,spring-.303,f*.742,.084,f,6)
    return glb('mid' if mid else ('cut_stone' if high else 'mass'),parts)

if __name__=='__main__':
    print('Spring line',round(spring,4),'m')
    for mode in [False,True]:build(mode)
    build(True,True)


