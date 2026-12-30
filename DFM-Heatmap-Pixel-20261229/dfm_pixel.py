"""DFM Android 1.201.37119.49. Offline reference for the no-background path.
Run: python -X utf8 dfm_pixel.py example.json -o demo
Requires numpy and Pillow. Keep DFM-metrics.csv beside this file.
"""
import argparse,csv,json,math,re
from pathlib import Path
import numpy as np
F=np.float32
HERE=Path(__file__).resolve().parent
with (HERE/'DFM-metrics.csv').open(encoding='utf-8-sig',newline='') as f:
    fields={r[1]:(r[0],r[3]) for r in list(csv.reader(f))[1:]}
special=('ScenePerformanceGPU','ScenePerformanceRT')
bands={'mobile':[(0,.8,'00ff00'),(.8,1,'ffff00'),(1,1.2,'ff0000'),(1.2,100,'9500da')],
       'hd':[(-1,1,'00ff00'),(1,1.2,'ffff00'),(1.2,1.4,'ff0000'),(1.4,2,'ff00ff'),(2,100,'0000ff')]}
def finite(x):
    y=F(x)
    if not np.isfinite(y):raise ValueError('仅支持有限单精度输入')
    return y
def reading(x,dtype):
    if dtype=='f32':return finite(x)
    if not isinstance(x,int) or isinstance(x,bool):raise TypeError(dtype+' 需要整数')
    if not (0<=x<2**int(dtype[1:]) if dtype[0]=='u' else -(1<<31)<=x<(1<<31)):raise ValueError(dtype+' 越界')
    return x
def to_f32(x):
    # Round unsigned 64-bit integers directly to 24 significant bits, ties to even.
    if isinstance(x,int) and x>=1<<53:
        n=x.bit_length()-24
        a,b=divmod(x,1<<n)
        x=(a+int(b>(1<<(n-1)) or (b==(1<<(n-1)) and a%2)))<<n
    return finite(x)
# Coordinates below identify the final producer stage. They are not addresses to read at runtime.
counts={'LoadedLevelNum':(1416,1460),'MaterialNum':(1016,1060),
        'StaticMeshComponentNum':(1256,1300),'ParticleCompNum':(1096,1140)}
arrays={'StaticMeshNum':480,'BatchStaticMeshNum':464,'MaterialInstanceNum':432,
        'BatchMaterialInstanceNum':416,'TextureNum':368,'Texture2DNum':352,
        'BatchTexture2DNum':336,'LightMapNum':320}
physics=['SP+112','SP+104','SP+88','SP+232','SP+512','SP+184','w20','SP+608',
         'SP+612','SP+616','SP+620','SP+624','SP+628','SP+632','SP+124','SP+128','SP+136','SP+144']
stream_offsets={120:(344,0),124:(344,8),132:(352,0),136:(352,8),144:(352,40),152:(352,48),
                160:(352,56),168:(352,64),176:(352,72),180:(352,80),184:(352,88)}
with (HERE/'DFM-metrics.csv').open(encoding='utf-8-sig',newline='') as f:
    offsets={r[1]:int(r[2]) for r in list(csv.reader(f))[1:]}
def vmrss_status(status):
    # Ordinary Android lines contain spaces before the integer. The caller filters VmRSS first.
    for line in status.splitlines(keepends=True):
        if line.startswith('VmRSS:'):
            if not line.endswith(' kB\n') or len(line)>=256:return 0
            token=line[:-4].rsplit(' ',1)
            if len(token)!=2:return 0
            m=re.match(r'\s*([0-9]+)',token[1])
            if not m:return 0
            val=int(m[1])
            if val>=1<<54:raise ValueError('kB 输入溢出')
            return val<<10
    return 0
def physics_counts(src):
    """Synthetic scene API responses. Actor and shape arrays are assumed stable between count and enumeration."""
    sta,dyn=src['static_actors'],src['dynamic_actors']
    u=lambda x:reading(x,'u32')
    values=[len(sta),len(dyn),len(sta)+len(dyn),u(src['active_actors']),u(src['active_transforms'])]+[0]*13
    for actor in sta+dyn:
        values[5]+=len(actor)
        for shape in actor:
            code=u(shape['type'])
            if code<7:values[7+code]+=1
            if u(shape['filter_word3'])&3==3:values[6]+=1
            if code not in (4,5) or not shape['query_ok'] or shape['returned_type']!=code:continue
            scale=np.asarray(shape['scale'],dtype='f4')
            if code==5:scale=np.abs(scale)
            quat=np.asarray(shape['rotation_xyzw'],dtype='f4')
            if scale.shape!=(3,) or quat.shape!=(4,):raise ValueError('需要三维缩放和四元数')
            if not np.all(np.isfinite(scale)) or not np.all(np.isfinite(quat)):continue
            with np.errstate(over='ignore'):
                mag=F(quat[1]*quat[1])
                for i in [0,2,3]:mag=F(float(quat[i])**2+float(mag))
                if not np.abs(np.sqrt(mag)-F(1))<F(.0001):continue
            if np.max(scale)>F(1e6) or np.min(scale)<F(1e-6):continue
            mesh=shape['mesh']
            if mesh is None:continue
            off=14 if code==4 else 16
            values[off]+=u(mesh['faces'])
            values[off+1]+=u(mesh['vertices'])
    return {name:values[(offsets[name]-196)//4]&0xffffffff for name,(kind,t) in fields.items()
            if kind=='位置' and 196<=offsets[name]<=264}


def rawvalue(name,src):
    """Inputs may be OS readings, resource subtotals or named slots in the final producer. See README."""
    if 'hism_snapshot' in src:
        from dfm_state5 import enumerate_objects
        snapshot=src['hism_snapshot']
        if (len(src)!=1 or name not in ('HISMComponentNum','HISMInstanceNum')
                or not isinstance(snapshot,dict)
                or set(snapshot)!={'objects','platform'}
                or not isinstance(snapshot['objects'],list)
                or snapshot['platform'] not in ('mobile','hd')):
            raise ValueError('hism_snapshot 单独提供 platform 和 objects，只能用于 HISM 组件或实例数')
        hism_counts=enumerate_objects(snapshot['objects'],snapshot['platform']=='hd')
        return hism_counts['components' if name=='HISMComponentNum' else 'instances']
    if 'mesh_demands' in src:
        from dfm_build import demand
        if len(src)!=1 or name!='RequiredStaticMeshPool':
            raise ValueError('静态网格需求只能单独用于 RequiredStaticMeshPool')
        return sum(demand(m)['size'] for m in src['mesh_demands'])&0xffffffff
    if 'mesh_snapshot' in src:
        from dfm_build import from_snapshot,KEYS
        if len(src)!=1 or name not in KEYS:
            raise ValueError('网格快照只能单独用于六个位置字段')
        return from_snapshot(src['mesh_snapshot'])['metrics'][name]
    def kb(key):
        v=reading(src[key],'u64')
        if v>=(1<<54):raise ValueError('kB 输入溢出')
        return v<<10
    def u32(key):return reading(src[key],'u32')
    def word(o):return u32('SP+'+str(o))
    if name in ('Memory','UsedPhysical'):
        if 'ue4.getUsedMemory' in src:
            v=reading(src['ue4.getUsedMemory'],'i32')
            if v<0:raise ValueError('不支持负的回调值')
            return v<<10
        if name=='Memory' and 'status' in src:return vmrss_status(src['status'])
        return kb('VmRSS_kB')
    if name=='AvailablePhysical':
        if src.get('MemAvailable_kB',0):return kb('MemAvailable_kB')
        return min(kb('MemFree_kB')+kb('Cached_kB'),reading(src['physical_cap_bytes'],'u64'))
    if name in ('TotleMemorySize','MeshMemorySize','MeshLODCount') and src.get('hd_collect_fresh',False):
        return 0
    if name=='StreamingTime':
        start=finite(src['load_begin']);end=finite(src['first_visible_ready'])
        if start<=0 or start>end:raise ValueError('需要已通过可见性检查的有效起止时间')
        return F(end-start)
    if name in ('LightMapSize','LightMapNum') and 'lightmaps' in src:
        used=set();total=0
        for item in src['lightmaps']:
            if item is None or item['id'] in used:continue
            used.add(item['id'])
            if item.get('no_platform_data',False):continue
            pixels=(reading(item['width'],'u32')*reading(item['height'],'u32'))&0xffffffff
            count=reading(item['mip_count'],'i32')
            selected=reading(item['selected_count'],'u32')&255
            total+=pixels>>(2*min(16,max(0,count-selected)))
        return len(used) if name=='LightMapNum' else total>>20
    if name=='LightMapSize' and 'accumulated_texels' in src:return reading(src['accumulated_texels'],'u64')>>20
    if name in ('TotleMemorySize','MeshMemorySize'):
        return reading(src['accumulated_bytes'],'u64')>>(10 if name=='MeshMemorySize' else 20)
    if name=='LevelPVSCullingCount':
        return (reading(src['GNumPVSCulledInvisibleLevels'],'i32')+reading(src['GNumPVSCulledUnloadedLevels'],'i32'))&0xffffffff
    if name=='LoadedLevelNum' and 'streaming_levels' in src:
        # Same object identities in a frame must agree on the LoadedLevel visibility bit.
        seen={src['persistent_level']};visibility={}
        for item in src['streaming_levels']:
            if item is None or not item['requested_visible']:continue
            key=item['loaded_level']
            if key is None:continue
            if visibility.setdefault(key,item['visible'])!=item['visible']:
                raise ValueError('同一关卡实例上的可见位不一致')
            if item['visible']:seen.add(key)
        return len(seen)
    if name in counts:
        slots,holes=counts[name]
        return (word(slots)-word(holes))&0xffffffff
    if name in arrays:return word(arrays[name])
    if name in ('HISMComponentNum','HISMInstanceNum'):
        acc=0
        for n,flag in src['accepted_components']:
            if reading(n,'i32')>0:acc+=n if name=='HISMInstanceNum' else int(not (flag&1))
        return acc&0xffffffff
    if name=='MeshLODCount':
        w=sum(reading(v,'u32')&255 for v in src['lod_inputs'])&0xffffffff
        return (w-(1<<32) if w>>31 else w)&0xffffffffffffffff
    scope,dtype=fields[name];off=offsets[name]
    if scope=='位置' and 196<=off<=264:
        if 'static_actors' in src:return physics_counts(src)[name]
        if off==204:return (word(112)+word(104))&0xffffffff
        if off>=216 and src.get('empty_actor_list'):return 0
        first=u32(physics[(off-196)//4])
        return (first+word(192))&0xffffffff if off==216 else first
    if scope=='视角' and off in stream_offsets:
        call,offset=stream_offsets[off]
        if 'streaming_assets' in src:
            if any(k.startswith('block344+') or k.startswith('block352+') for k in src):
                raise ValueError('请单独提供流送快照或统计块')
            from route_model import pool_totals
            return pool_totals(src['streaming_assets'])[1][offset//8] if call==344 else 0
        v=reading(src[f'block{call}+{offset}'],'u64')
        return v&0xffffffff if dtype=='u32' else v
    raise ValueError('该指标需要已经写入的字段值')
def getvalue(point,name):
    if name in special:return F(0)
    scope,dtype=fields[name]
    def fetch(v):
        if 'raw' in v and name in v:raise ValueError('每条记录只能提供 raw 或字段值其中之一')
        return reading(v[name] if name in v else rawvalue(name,v['raw']),dtype)
    if scope=='位置':return to_f32(fetch(point['position']))
    return to_f32(max([0]+[fetch(v) for v in point['views']]))
def geometry(xy):
    lo=xy.min(axis=0);hi=xy.max(axis=0);span=hi-lo
    if not np.all(span>0) or not np.all(np.isfinite(span)):raise ValueError('无有效二维跨度')
    k=int(np.max(F(1024)/span))
    w,h=(int(v)*k for v in span)
    if min(w,h)<=0:raise ValueError('该路径推导出的图像尺寸为零，未自行放大或钳位')
    if w*h>33554432:raise ValueError('复算器限制为 32M 像素')
    return lo,hi,k,w,h,np.array([w,h],dtype='f4')/span
def project(p,geom):
    lo,hi,k,w,h,scale=geom
    if not ((p>lo)&(p<hi)).all():return None
    col,row=map(math.floor,(p-lo)*scale)
    idx=row*w+col
    return divmod(idx,w) if 0<=idx<w*h else None
def propagate(a,radius=20):
    # Synchronous 8-neighbour propagation. Only previously empty cells can change.
    a=a.copy()
    rings=np.where(a>=0,0,-1).astype(np.int16)
    for r in range(1,radius+1):
        p=np.pad(a,1,constant_values=-1)
        b=np.maximum(p[1:-1],p[:-2]);np.maximum(b,p[2:],out=b)
        c=np.maximum(b[:,1:-1],b[:,:-2]);np.maximum(c,b[:,2:],out=c)
        fill=(a<0)&(c>=0)
        if not fill.any():break
        a[fill]=c[fill];rings[fill]=r
    return a,rings
def palette(value,ref,kind='mobile',gradient=False,scale=1):
    # Returns RGBA and the float32 quantity compared to intervals.
    a=np.asarray(value,dtype='f4')
    ref=finite(ref);scale=finite(scale)
    if ref<0:raise ValueError('参考值为负，不出图')
    if gradient and scale<=0:scale=F(1)
    with np.errstate(divide='ignore',invalid='ignore',over='ignore'):
        ratio=a/ref
        if gradient:ratio=ratio/scale
    rgba=np.zeros(a.shape+(4,),np.uint8)
    valid=a>=0; table=bands[kind]
    rgba[valid]=list(bytes.fromhex(table[-1][2]))+[255]
    prev=np.array([0,255,0],np.float64)
    for lo,hi,col in table:
        lo,hi=F(lo),F(hi)
        rgb=np.array(list(bytes.fromhex(col)),np.float64)
        lower,upper=(lo,hi) if gradient else (lo*scale,hi*scale)
        mask=valid&(ratio>=lower)&(ratio<upper)
        if gradient:
            # ARM64 0x92E9E24..38 uses hi - value. Conversion stores only the low byte.
            t=(ratio[mask]-lo)/(hi-ratio[mask])
            v=(prev+t.astype('f8')[:,None]*(rgb-prev)).astype('f4')
            i=np.clip(v.astype('f8'),-2147483648,2147483647).astype('i8')
            rgba[mask,:3]=(i&255).astype('u1')
        else:rgba[mask,:3]=rgb
        prev=rgb
    return rgba,ratio
def calculate(case):
    name=case['metric'];q=case['quality'];kind=case['palette'];points=case['points']
    if name not in special and name not in fields:raise ValueError('未支持的指标')
    if q not in range(5) or len(case['references'])!=5:raise ValueError('按 VeryLow 到 VeryHigh 提供五档参考值')
    ref=finite(case['references'][q])
    if ref<0:raise ValueError('参考值为负，不出图')
    xy=np.array([p['xy'] for p in points],dtype='f4')
    if xy.ndim!=2 or xy.shape[1]!=2 or not np.all(np.isfinite(xy)):raise ValueError('需要有效 XY 记录')
    g=geometry(xy);lo,hi,k,w,h,_=g
    a=np.full((h,w),-1,dtype='f4');events=[]
    for i,p in enumerate(points):
        rc=project(xy[i],g)
        if rc is None: events.append(dict(point=i,excluded=True));continue
        r,c=rc;val=getvalue(p,name)
        a[r,c]=val if name in special else max(a[r,c],val)
        events.append(dict(point=i,pixel=[c,r],index=r*w+c,reading=float(val),merged=float(a[r,c])))
    values,d=propagate(a)
    rgba,ratio=palette(values,ref,kind,name in special)
    detail=[]
    for c,r in case.get('inspect',[]):
        if not (0<=c<w and 0<=r<h):raise ValueError('查询坐标越界')
        v=values[r,c];rd=ratio[r,c];distance=int(d[r,c])
        sources=[]
        if distance>=0:
            for e in events:
                if 'pixel' not in e:continue
                x,y=e['pixel']
                if max(abs(c-x),abs(r-y))==distance and e['reading']==v:sources.append(e['point'])
        detail.append(dict(pixel=[c,r],index=r*w+c,ring=distance,value=None if v<0 else float(v),
            ratio=None if v<0 else float(rd) if np.isfinite(rd) else str(rd),
            RGBA='#'+rgba[r,c].tobytes().hex().upper(),matching_points=sources))
    summary=dict(metric=name,palette=kind,quality=q,reference=float(ref),minimum=lo.tolist(),maximum=hi.tolist(),
        k=k,size=[w,h],source_pixels=int((d==0).sum()),filled=int((d>0).sum()),blank=int((d<0).sum()),
        events=events,pixels=detail)
    return summary,values,d,rgba
def main():
    from PIL import Image
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case',type=Path);p.add_argument('-o',type=Path,default=Path('output'))
    args=p.parse_args();args.o.mkdir(exist_ok=True,parents=True)
    s,v,d,rgba=calculate(json.loads(args.case.read_text(encoding='utf-8-sig')))
    Image.fromarray(rgba).save(args.o/'map.png')
    np.savez_compressed(args.o/'pixels.npz',value=v,ring=d)
    line=json.dumps(s,ensure_ascii=False,indent=2,allow_nan=False)
    (args.o/'trace.json').write_text(line+'\n',encoding='utf8')
    print(line)
if __name__=='__main__':main()

