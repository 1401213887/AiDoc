"""DFM 1.201.37119.49 · 独立复算，标准库。原始二进制和执行环境不在包中。

不带参数核对本包的本地对照记录。--pixels 还会用 dfm_pixel、NumPy 和 Pillow 比较完整图。
--objects 接受枚举输入 JSON 列表。每行为 [类, 分组或 null, 异世界, 未入选层, 标志字节, a, b]。
类 0 为标准 HISM，1 为 OpenWorld HISM，2 为受测普通组件。a、b 为服务返回后的数。
"""
from pathlib import Path
from itertools import product
from collections import defaultdict
import csv, json, math, argparse, hashlib

ROOT = Path(__file__).resolve().parent / "state5"
BUILD = "8cbb29a1d7283485daf2afc5f257fefb76e96b13"
U32 = (1 << 32) - 1
def i32(n):
    return ((n + (1 << 31)) & U32) - (1 << 31)

def require(ok, where):
    if not ok:
        raise ValueError(f"记录不一致 {where}")

def tick5(counter, cursor=0, stop=0, step=0, capture=-1, pre=0):
    """外层 OnTick 与状态 5 默认段。pre 只模拟 Collect 的前置返回码，外部实现的副作用不在模型里。"""
    admitted = stop != 1 or step >= 1
    pinned = admitted and capture > 0
    dec = admitted and pre != 2
    writes = ([48] if pinned else []) + ([272] if dec else []) + ([288] if admitted else []) + [464]
    return dict(admitted=int(admitted), overridden=int(pinned), state=5,
                cursor=capture if pinned else cursor, counter=i32(counter-int(dec)),
                objectWrites="|".join(map(str, writes)))

def count_set(rows, hd=False):
    """输入为已筛选的集合快照。孔洞用类 null 表示，资产名称不参与。"""
    components = instances = refreshes = names = 0
    for kind, a, b, group, _ in rows:
        if kind is None:
            continue
        names += group is not None
        if kind == 0:
            num = i32(a)
        elif kind == 1 and not hd:
            num = i32(a+b)
        else:
            continue
        refreshes += 1
        if num > 0:
            instances = (instances + num) & U32
            components = (components + int("rocks" not in (group or "").lower())) & U32
    return components, instances, refreshes, names

def enumerate_objects(objects, hd=False):
    first, second = [], []
    for i, row in enumerate(objects):
        require(isinstance(row, (list,tuple)) and len(row)==7, f"第 {i+1} 个对象的结构")
        kind, group, other, excluded, flags, a, b = row
        require(kind in (0,1,2) and other in (0,1) and excluded in (0,1) and
                (group is None or isinstance(group,str)) and isinstance(flags,int) and 0<=flags<=255
                and all(isinstance(v,int) and i32(v)==v for v in (a,b)), f"第 {i+1} 个对象的值")
        if not (flags & 3) or other or excluded:
            continue
        snapshot = (kind,a,b,group,None)
        if group is not None:
            first.append(snapshot)
        if hd and kind == 0:
            second.append(snapshot)
    c, n, _, _ = count_set(second if hd else first, hd)
    return dict(first=len(first), second=len(second), staticComponents=len(first), components=c, instances=n)

def read_json(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8-sig"))
def rows(key, count=None):
    with (ROOT/("s5-"+key+".csv")).open(encoding="utf-8-sig",newline="") as f:
        out=list(csv.DictReader(f))
    require(count is None or count==len(out),key+" 行数")
    return out
def match(r, **wanted):
    for k,v in wanted.items():
        require(r[k]==str(v), f"{k} 实际 {r[k]}，预期 {v}。{r}")
def close(a,b):
    require(math.isclose(float(a),b,abs_tol=0.00001),f"{a} vs {b}")
def by(rows0, *keys):
    out=defaultdict(list)
    for r in rows0:
        out[tuple(r[k] for k in keys)].append(r)
    return out

def route(k):
    if k==4:
        return "0>1>6"
    return "0>1>2>3>3>4>" + ("8>8>8>" if k==2 else "") + "5"

def check_start(data):
    seen=set()
    for r in data:
        k,h,s,w=(int(r[x]) for x in ("kind","hd","soc","gpuWait"))
        seen.add((k,h,s,w))
        n=int(k!=4)
        match(r, command=1+k, route=route(k), configured=s,
              poses=((8,5),(2,1),(1,1),(8,5),(0,0))[k][h],
              locations=n, views=int(k not in (1,4)), receipts=(5 if k==2 else 3*n),
              updates=64*n,counter=i32(s-64) if n else -1,state=5 if n else 6,cursor=0)
    require(seen==set(product(range(5),[0,1],[2,0,1,60,-1],[60,1,0])) and len(data)==len(seen),"启动组合")
    return sum(int(r["updates"]) for r in data)

def check_gm():
    tests=by(rows("gm",352),"kind","hd","initialWait")
    require(len(tests)==32,"命令组合")
    for (k,h,n),ev in tests.items():
        cursor=0
        counter=int(n)
        ticks=len(route(int(k)).split(">"))-1
        require(len(ev)==11,"命令步数")
        for j,r in enumerate(ev):
            cur=tick5(counter,cursor,*(int(r[s]) for s in ("profileStop","profileStep","captureFrame")))
            ticks+=cur["admitted"]
            match(r,step=j,locations=1,views=int(k!="1"),allFrames=ticks,**cur)
            counter=cur["counter"]
            cursor=cur["cursor"]
    return len(tests)

def check_chain(data):
    tests=by(data,"kind","hd","stimulus")
    require(len(tests)==24 and len(data)==168,"联测数量")
    objects=read_json("s5-enumerate-inputs.json")[0][1]
    for (k,h,signal),ev in tests.items():
        require(len(ev)==7,"联测步数")
        has_view=k!="1"
        totals=enumerate_objects(objects, h=="1")
        for j,r in enumerate(ev):
            gpu={"cold":0, "control":12000, "vary":j*3400}[signal]
            draws=int(signal!="vary" or j%2==0)*2
            match(r,frame=j,views=int(has_view),DrawCalls=draws,Primitives=12*draws,RTticks=13000,GPUticks=gpu,
                  innerDC=0,mainDC=0 if has_view else "-",counter=1-j,state=5,cursor=0)
            close(r["outerRT"],13)
            close(r["outerGPU"],gpu/1000)
            close(r["innerGPU"],0)
            if has_view:
                close(r["mainGPU"],0)
            else:
                match(r,mainGPU="-")
            if "components" in r:
                for name in ("staticComponents","components","instances"):
                    match(r,**{name:totals[name] if has_view else 0})
    return len(tests)

def check_receipts(data):
    labs={"none","outgoing","before_queue","before_timer","matched","suffix","fold","mismatch","overwrite"}
    trials=set()
    for r in data:
        signal=r["timing"]
        kind,hd=int(r["kind"]),int(r["hd"])
        req=int(r["request"])
        key=(kind,hd,req,signal)
        require(key not in trials,"重复时序")
        trials.add(key)
        if kind!=2:
            match(r,timing="unrequested",timerSource="-",nextSource=0,request=0,response=17,firstResult=5,
                  finalState=5,cursor=0,finalCounter=1,views=int(kind!=1),outgoing=0)
            continue
        last=0
        if signal in ("before_timer","matched","fold"):
            last=req
        elif signal in ("mismatch","overwrite"):
            last=req+1
        first=5 if req and last==req else 8
        match(r,timerSource=req,nextSource=req+1,response=last,firstResult=first,finalState=5 if req else 8,
              cursor=0,finalCounter=-2 if req else -1,views=int(req!=0),outgoing=2)
    expected=set(product([2],[0,1],[0,1,17,1001],labs))|set(product([0,1,3],[0,1],[0],["unrequested"]))
    require(expected==trials,"回执覆盖")
    return len(trials)

def check_order(data):
    tests=by(data,"kind","hd","stimulus","collector")
    require(len(tests)==52 and len(data)==672,"时序组合")
    for (k,h,s,c),ev in tests.items():
        seq=list(map(int,route(int(k)).split(">")))+[5]*6
        require(len(ev)==len(seq)-1,"时序长度")
        remaining=-1
        for j,(prev,state,r) in enumerate(zip(seq,seq[1:],ev)):
            pulse=(s=="always" or s=="sample" and prev==4 or s=="capture" and prev==8
                   or s=="wait" and prev==5 and remaining==0)
            if state==5:
                remaining=remaining-1 if prev==5 else 2
            valid=state==5 and k!="1"
            match(r,tick=j,prev=prev,state=state,GPUticks=12000*int(pulse),RTticks=13000*int(pulse),
                  DrawCalls=2*int(pulse),signalAccesses=0,auxiliaryAccesses=0,locations=int(j>0),
                  views=int(valid),mainDC=0 if valid else "-",mainGPU="0.0" if valid else "-",
                  cursor=0,counter=remaining)
    return len(tests)

def check_empty():
    for r in rows("empty",80):
        k=int(r["kind"])
        last=r["areaCount"]=="1"
        action={1:"pso",4:"pix"}.get(k,"save")
        image=action=="save" and r["upload"]=="1"
        require(not 0<=int(r["index"])<int(r["poses"]),"空位置测试有有效索引")
        match(r,locations=0,action=action,imageEntering=int(image),size="0x0" if image else "-",
              route="0>1>6>7>10>13" if last else "0>1>6>0",next=13 if last else 0,
              queryAfter=(1 if k in (3,4) else 2001) if last else 0,queueQueries=3 if last else 0)

def check_sources():
    for r in rows("guard",80):
        step=r["entry"]!="Dump" and r["pre_flag_out"]!="2"
        match(r,state=5,cursor=7,remaining_from_2=2-int(step),basepass="untouched",gpu="untouched")
    for r in rows("collector",64):
        match(r,inner_basepass=0,profile_state=5,cursor=7,main_basepass=137)
        close(r["main_gpu"],12.5)
        close(r["inner_gpu"],0)
        for name in ("rt","gpu"):
            close(r["stats_"+name],int(r[name+"_cycles"])/1000)
    for r in rows("vk-read",88):
        match(r,delta=int(r["end"])-int(r["start"]),rhi_ticks=0)
        for suffix in ("24","104"):
            close(r["separated_reader_seconds_"+suffix],int(r["delta"])/1e9)
    for r in rows("vk-present",176):
        match(r,rhi_ticks=0)
    for r in rows("draw-roll",160):
        sent={"no_draw":0,"two_direct":2,"second_skipped":1,"multi_then_full":2}[r["fixture"]]
        match(r,emitted=sent,DrawCalls=2*int(sent>0),Primitives=24*int(sent>0),
              state=5,location=7,main_DC_sentinel=137)
    table=defaultdict(set)
    for r in rows("latch",128):
        seq=lambda t:tuple(int(r[f+"_"+t]) for f in ("support","frequency","latch"))
        table[seq("in")].add(seq("out"))
    seen={(0,0,0)}
    while True:
        more=seen.union(*(table[x] for x in seen))
        if more==seen:
            break
        seen=more
    require(seen=={(0,0,0),(0,0,1),(0,10**9,1)},"串行初始化闭包")
    zeros={72,76,80,84,88,152,160}
    keep={108,112,116,120,124,128,132,192,268,272,276,280,284}
    groups=by(rows("location",2880),"hd","staticMeshes","seed","light")
    require(len(groups)==48,"位置字段组数")
    for ev in groups.values():
        require(len({r["key"] for r in ev})==60,"位置字段数量")
        require({int(r["offset"]) for r in ev if r["sentinel"]!="-"}==zeros|keep,"位置观测范围")
        for r in ev:
            off=int(r["offset"])
            if off in zeros:
                require(bool(r["writeSites"]),"无清零记录")
                match(r,final=0)
            elif off in keep:
                match(r,writeSites="",final=r["sentinel"])

def check_hism():
    candidates=read_json("s5-enumerate-inputs.json")
    require(len(candidates)==437,"原始枚举组合")
    for n,r in enumerate(rows("enumerate",874)):
        ix,h=divmod(n,2)
        label,objects=candidates[ix]
        match(r,id=ix,kind=label,hd=h,candidates=len(objects),**enumerate_objects(objects,bool(h)))
    plain=[0,5,0,"Leaves","Rocks"]
    rock=[0,7,0,"SM_rOcKs_canyon","Grass"]
    pool=read_json("s5-hism-inputs.json")
    starter=[("names",[plain,rock],[rock,plain]),("empty_hd",[plain,[1,6,2,"Shrub","tree"]],[])]
    full=[(h,*entry) for h in (False,True) for entry in starter]+[(h,*entry)for h in (0,1)for entry in pool]
    require(len(full)==538,"集合数")
    for r,(h,label,base,extra) in zip(rows("hism",538),full):
        a=count_set(base)
        b=count_set(extra,True) if h else a
        match(r,fixture=label,hd=h,slots=len(base),hdSlots=len(extra),
              groupReads=a[3]+h*b[3],refreshes=a[2]+h*b[2],firstComponents=a[0],
              firstInstances=a[1],components=b[0],instances=b[1])

def check_maps(pixels):
    if pixels:
        import dfm_pixel
        import numpy as np
        from PIL import Image
    checked=0
    for suffix,pal,n in product(("Component","Instance"),("mobile","hd"),range(2)):
        metric="HISM"+suffix+"Num"
        stem="s5-"+metric+"-"+pal+str(n)
        test=read_json(stem+".json")
        data=test["input"]
        require(data["metric"]==metric and data["palette"]==pal and len(test["objects"])==len(data["points"])==4,stem)
        for inputs,pt in zip(test["objects"],data["points"]):
            result=enumerate_objects(inputs,pal=="hd")
            require(pt["position"][metric]==result[suffix.lower()+"s"],stem)
        image=ROOT/(stem+".png")
        require(hashlib.sha256(image.read_bytes()).hexdigest()==test["sha256"],stem)
        if pixels:
            r,scalar,_,rgba=dfm_pixel.calculate(data)
            rawcase=json.loads(json.dumps(data))
            for point,objects in zip(rawcase['points'],test['objects']):
                point['position']={'raw':{'hism_snapshot':{'platform':pal,'objects':objects}}}
            rawreport,rawscalar,_,rawrgba=dfm_pixel.calculate(rawcase)
            require(np.array_equal(scalar,rawscalar) and np.array_equal(rgba,rawrgba) and rawreport['pixels']==r['pixels'],stem+' 原始组件')
            require(r["pixels"][0]==test["pixel"],stem+" 目标格")
            with Image.open(image) as im:
                require(np.array_equal(np.asarray(im.convert("RGBA")),rgba),stem+" 全图")
        checked+=1
    return checked

def verify(pixels=False):
    total=check_start(rows("start",150))
    controls=check_gm()
    data=rows("chain",168)
    original=rows("joint",168)
    require(all(all(r[k]==v for k,v in src.items()) for r,src in zip(data,original)), "简化路径与完整路径")
    shared=check_chain(data)
    pix=check_receipts(rows("pixroute",78))
    order=check_order(rows("order",672))
    check_empty()
    check_sources()
    check_hism()
    maps=check_maps(pixels)
    return dict(build=BUILD,starts=150,admitted=total,command_groups=controls,shared_runs=shared,
                timing_runs=order,receipt_tests=pix,empty=80,enumerations=874,sets=538,verified_maps=maps,
                compared_png_pixels=maps*1024*1024 if pixels else 0,
                scope="离线合成对照。不能证明实机有正常换点或主视角渲染写入。")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pixels",action="store_true",help="同时用 dfm_pixel.py 比对 8 张整图")
    p.add_argument("--objects",type=Path,help="读取单个对象列表并输出两种分支的计数")
    args=p.parse_args()
    if args.objects:
        objects=json.loads(args.objects.read_text(encoding="utf-8-sig"))
        result={k:enumerate_objects(objects,h) for k,h in (("mobile",False),("hd",True))}
    else:
        result=verify(args.pixels)
    print(json.dumps(result,ensure_ascii=False,indent=2))
