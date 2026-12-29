"""以原始状态文本、视角明细投影及 PNG 交叉校验。仅适用于本目录合成样例。"""
from pathlib import Path
import hashlib, json, copy, csv
import numpy as np
from PIL import Image
from dfm_pixel import calculate, rawvalue, palette, fields, getvalue
ROOT=Path(__file__).resolve().parent

def read(name):
    return json.loads((ROOT/name).read_text('utf-8-sig'))

def quality(requested, internal_override=None):
    """请求已转为整数。忽略运行时重新应用配置的影响。"""
    enc=[0,1,2,3,4,12,7,8,9,5,10,11]
    dec=[0,1,2,3,4,9,5,6,7,8,10,11]
    external=requested&255
    stored=enc[external] if external<len(enc) else 12
    effective=stored if internal_override is None else internal_override&255
    return stored,dec[effective] if effective<len(dec) else 5

def image_fields(metric,area,q,filename,stamp,tag):
    """仅返回图片业务字段。限定普通文件名和演示所用的字符范围。"""
    if q not in range(5) or not stamp.isdigit() or len(stamp)!=14:raise ValueError('画质或时间串')
    if any(not s or any(c in s for c in '/\\\"\r\n') for s in (metric,area,filename,tag)):raise ValueError('输入超出演示范围')
    world=f'Profile_{q}_{area}'
    item=dict(camera=metric,worldname=world,pic_name=filename)
    return dict(tag=tag,data=dict(platform='Android',version=stamp,pics=[item])), '/'.join((world,metric,filename))

def feedback(transport,response,previous_count,results):
    """匹配当前文件，图片对象存在，异步。每个结果给出一条元数据回调的布尔值。"""
    if previous_count<0:raise ValueError('仅演示非负计数')
    pending=bool(transport and response)
    count=previous_count
    depths=[]
    for depth in (1,2,3):
        if not pending:break
        count+=1
        if count>5:
            pending=False
            break
        depths.append(depth)
        if len(results)<depth:break
        pending=not results[depth-1] and depth<3
    return dict(depths=depths,counter=count,pending=pending)

def swatch(q,ref,kind='mobile'):
    rgba,_=palette([q],ref,kind,True)
    return '#'+rgba[0].tobytes().hex().upper()

def check(condition,message):
    if not condition:raise ValueError(message)

def replay(sample,png=None):
    full=sample['input']
    reduced=copy.deepcopy(full)
    check(full['metric']=='Memory' and full['palette']=='mobile','输入指标或色表')
    check(len(sample['projection'])==len(full['points']),'位置数')
    for i,(p,flat) in enumerate(zip(reduced['points'],sample['projection'])):
        series=[rawvalue('Memory',v['raw']) for v in p.get('views',[])]
        check(flat==dict(index=i,bytes_by_view=series,flat_key_count=146 if series else 0,
                         flat_memory=series[0] if series else None),f'位置 {i} 明细或平铺记录不符')
        if series:p['views']=[{'Memory':flat['flat_memory']}]
    u,v,d,rgba=calculate(full)
    f,vf,df,rgbaf=calculate(reduced)
    diff=int(np.any(rgba!=rgbaf,axis=2).sum())
    changed=int(np.count_nonzero(v!=vf))
    check(diff==sample['changed_pixels'] and np.array_equal(d,df),'颜色差异或补洞不符')
    check(u['pixels']==sample['full'] and f['pixels']==sample['reduced'],'抽查记录不符')
    if png is not None:
        with Image.open(png) as im:
            check(im.mode=='RGBA' and np.array_equal(np.asarray(im),rgba),'整图逐通道不符')
    return dict(pixel=[200,200],full=[int(v[200,200]),u['pixels'][0]['RGBA']],
                first=[int(vf[200,200]),f['pixels'][0]['RGBA']],different_values=changed,
                different_colors=diff,source=u['source_pixels'],filled=u['filled'],blank=u['blank'])

def compare_second_view(data):
    """验证只改变 B 时，相同首视角记录可以产生不同整图。"""
    hi,lo=data['cases']
    unchanged=copy.deepcopy(hi['input'])
    def second_status(d):
        return d['points'][2]['views'][1]['raw']
    check(rawvalue('Memory',second_status(unchanged))==2415919104,'高读数 B')
    check(rawvalue('Memory',second_status(lo['input']))==1744830464,'低读数 B')
    second_status(unchanged).update(second_status(lo['input']))
    check(unchanged==lo['input'],'仅允许改 B')
    check([r['flat_key_count'] for r in hi['projection']]==data['fixed_keys']==[0,0,146,146,146],'固定键数')
    check([r['flat_memory'] for r in hi['projection']]==[r['flat_memory'] for r in lo['projection']],'平铺 Memory')
    results=[]
    for i,(case,filename) in enumerate(zip((hi,lo),('Memory-native-lab.png','Memory-second-low.png'))):
        png=ROOT/filename
        check(hashlib.sha256(png.read_bytes()).hexdigest()==data['png_sha256'][i],'高低样例图指纹')
        results.append(replay(case,png))
    _,v,d,c=calculate(hi['input'])
    _,w,e,b=calculate(lo['input'])
    y,x=np.ogrid[:1024,:1024]
    left=np.maximum(abs(x-200),abs(y-200))
    right=np.maximum(abs(x-208),abs(y-200))
    affected=(left<=20)&(left<right)
    check(np.array_equal(d,e) and np.array_equal(v!=w,affected),'距离或标量差异范围')
    check(np.array_equal(np.any(c!=b,axis=-1),affected),'通道差异范围')
    check(int(affected.sum())==data['different_colors']==data['different_values'],'差异像素总数')
    return dict(high=results[0]['full'],low=results[1]['full'],same_flat_memory=True,
                direct=int((affected&(d==0)).sum()),filled=int((affected&(d>0)).sum()),
                changed=int(affected.sum()))

def audit_view_table():
    """从随包输入逐项重算 64×64 固定缓冲的源点与受影响格数。"""
    seen=set()
    with (ROOT/'DFM-view-comparison.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            n=r['指标']
            check(n not in seen and fields.get(n)==(r['层级'],r['类型']),n)
            seen.add(n)
            conv=float if r['类型']=='f32' else int
            a=conv(r['位置或首视角'])
            values=[]
            for col,other in [('高组','高组第二视角'),('低组','低组第二视角'),('平铺',None)]:
                pt=dict(position={n:a},views=[{n:a}])
                if other and r['层级']=='视角':pt['views'].append({n:conv(r[other])})
                v=getvalue(pt,n)
                rgba=palette([v],int(r['合成预算']),r['色表'])[0]
                color='#'+rgba[0].tobytes().hex().upper()
                check(float(v)==float(r[col+'值']) and color==r[col+'RGBA'],n+' / '+col)
                values.append((float(v),color))
            check(values[1]==values[2] and (values[0]!=values[1])==(r['层级']=='视角'),n+' 变化')
            check(int(r['高低组差异格数'])==(41*41 if values[0]!=values[1] else 0),n+' 格数')
    check(seen==set(fields),'字段集合')
    return {k:sum(fields[n][0]==k for n in seen) for k in ('位置','视角')}

def verify():
    data=read('relay-sample.json')
    check(data['type']=='synthetic-experiment','来源标志')
    png=ROOT/'Memory-native-lab.png'
    check(hashlib.sha256(png.read_bytes()).hexdigest()==data['primary_png_sha256'],'PNG 指纹')
    cases=data['cases']
    check(cases[0]['input']==read('memory-status.json') and len(cases)==2,'原始输入')
    reports=[replay(cases[0],png),replay(cases[1])]
    demo=read('relay-image-fields.json')
    item=demo['data']['pics'][0]
    envelope,alias=image_fields('Memory','Lab',2,item['pic_name'],'20261229012345','test-run')
    check(dict(example='synthetic',**envelope)==demo,'图片业务字段')
    collision=read('relay-collision.json')
    check(collision['build']==data['build'] and collision['cases'][0]==cases[1],'同版样例')
    return dict(synthetic=True,views=audit_view_table(),Memory=reports,second_view=compare_second_view(collision),file_alias=alias,
                default_pair_zero_budget={k:swatch(0,0,k) for k in ['mobile','hd']},
                deferred=feedback(True,True,0,[]),three_failed_callbacks=feedback(True,True,0,[False]*3))

if __name__=='__main__':
    print(json.dumps(verify(),indent=2,ensure_ascii=False,allow_nan=False))

