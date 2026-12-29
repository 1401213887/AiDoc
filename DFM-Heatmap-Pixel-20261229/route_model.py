"""Offline model of the sampled part of ProfilePrepareData. No dependencies."""
from math import sin,cos,radians,fmod
def match(full,key):
    # Known matched code units, ASCII folding only.
    return bool(key) and len(full)>=len(key) and all(
        a==b or (a.isascii() and b.isascii() and a.lower()==b.lower())
        for a,b in zip(full[-len(key):],key))
def quaternion(angles):
    p,y,r=[radians(fmod(v,360.))/2 for v in angles]
    sp,sy,sr=map(sin,(p,y,r))
    cp,cy,cr=map(cos,(p,y,r))
    return (cr*sp*sy-sr*cp*cy,-cr*sp*cy-sr*cp*sy,cr*cp*sy-sr*sp*cy,cr*cp*cy+sr*sp*sy)
def predict(kind,hd,oc,stride,debug,area,regions,normal,pso,pitches,yaws,custom,previous=0,start=0,oc_step=10,hd_step=2):
    if min(oc_step,hd_step)<1:raise ValueError('Only positive position strides are covered')
    rows=pso if kind==1 else normal
    picked=[];detail=[];poses=[];flags=[];total=previous
    if kind in (0,1,3):
        points,detail=next(((pts,d) for key,pts,d in rows if match(area,key)),([],[]))
        picked=points[::oc_step if oc else hd_step if hd else 1]
    if kind in (0,3):
        if not previous:
            total=sum(len(picked) if oc else len(pts) for key,pts,d in rows
                      if any(match(region,key) for region in regions))*len(pitches)*len(yaws)
        for i,pos in enumerate(picked):
            if debug>0 and i>=debug-1:break
            for j,p in enumerate(pitches):
                for k,y in enumerate(yaws):
                    poses.append((pos,(p,y,0)))
                    flags.append(int(j==0 and k==0))
    elif kind==1:
        poses=[(pos,(0,y,0)) for pos in picked for y in (0,90,180,270)]
    elif kind==2:
        poses=list(custom)
    return dict(poses=poses[::max(1,stride)],flags=flags,detail=detail,total=total,cursor=start if kind==1 else 0)
def sample():
    return dict(area='Map_EAST',regions=['Map_EAST','West','EAST'],
        normal=[('East',[(i*100,25,7*i) for i in range(5)],[(11,12,13)]),
                ('west',[(700,0,0),(900,0,0)],[])],pso=[('east',[(41,9,2),(42,9,2)],[])],
        pitches=[-15,15],yaws=[0,90,180],custom=[((1,2,3),(-30,370,12)),((4,5,6),(0,0,60))])

def pool_totals(assets):
    """Return three int64 sums and the low words copied to the view. Input is a post-update snapshot."""
    sums=[0,0,0]
    for valid,cat,a,b,sizes in assets:
        if type(valid) not in (bool,int) or valid not in (0,1):raise ValueError('Invalid presence flag')
        if not valid:continue
        if type(cat) is not int or not 0<=cat<3:raise ValueError('Unknown asset category')
        if not all(type(x) is int and -2**31<=x<2**31 for x in (a,b)):raise ValueError('Expected two signed int32 demands')
        if len(sizes)!=16 or not all(type(x) is int and -2**31<=x<2**32 for x in sizes):
            raise ValueError('Expected 16 signed int32 values or uint32 bit patterns')
        k=max(a,b)
        if 1<=k<=16:sums[cat]+=((int(sizes[k-1])+2**31)%2**32)-2**31
    return tuple(sums),tuple(s&0xffffffff for s in sums)
def demo_resources():
    return [(True,0,1,2,[300,700]+[0]*14),(True,0,1,0,[500]+[0]*15),
            (True,1,16,3,[0]*15+[850]),(True,2,1,0,[911]+[0]*15),
            (False,0,1,1,[10101]*16),(True,0,17,1,[99999]*16)]

if __name__=='__main__':
    for kind in range(5):
        result=predict(kind,True,False,4,-1,**sample())
        print(kind,'poses',len(result['poses']),'flags',len(result['flags']),'total',result['total'])
        for pos,angles in result['poses']:
            print(pos,angles,tuple(round(x,6) for x in quaternion(angles)))

