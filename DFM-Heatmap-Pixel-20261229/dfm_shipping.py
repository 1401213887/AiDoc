"""Recheck the published Shipping study using Python 3.9+ and the CSVs only.
This recomputes model predictions and checks recorded observations. It does not run the game.
"""
import argparse
import csv
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = dict(anchors=91, benchmark=24, branches=80, end=48, engine=2, enum=7, gr=24,
             identity=4, issue=37, literals=36, lua=64, thread=128, matrix=3456, members=226, names=20,
             othercmd=10, otherreads=404, otherreduce=12, paths=5, pose=192, round=225, **{"print":60},
             receive=140, roots=74, sections=2, uses=31, waitcfg=20)
GROUPS = "SceneRendering InitViews physics Engine Memory Foliage".split()
COMMANDS = ["stat "+x+" -nodisplay" for x in GROUPS]
COUNTERS = [-2147483648,-2,-1,0,1,2,60,2147483647]
POSES = ["same","far","last","dump","more"]
NAMES = ["off","batch","fake","removed"]
BITS = [0,1]

def require(test, where):
    if not test:
        raise ValueError("Evidence mismatch at "+str(where))

def as_rows(rows):
    return [tuple(x.values()) for x in rows]

def read(base=HERE):
    folder=Path(base)
    if (folder/"shipping").is_dir():
        folder /= "shipping"
    tables={}
    for name,n in SIZES.items():
        path=folder/("s5-ship-"+name+".csv")
        with path.open(encoding="utf-8-sig",newline="") as f:
            data=csv.DictReader(f,strict=True)
            fields=data.fieldnames
            require(fields and len(set(fields))==len(fields),path)
            rows=list(data)
            require(len(rows)==n and all(None not in r and None not in r.values() for r in rows),path)
            tables[name]=rows
    return tables

def stamp(t):
    require([r["label"] for r in t["enum"]]==["Unknown","Debug","DebugGame","Development","Shipping","Test","Unknown"],"enum")
    for i,r in enumerate(t["enum"]):
        require(int(r["code"])==i and r["addrSlot"]==(hex(0x1e8e8e18+8*(i-1)) if 1<=i<=5 else "-"),r)
    require([r["code"] for r in t["identity"]]==["4","4","4","-"] and
            all(r["name"]==t["enum"][4]["label"] for r in t["identity"]),"identity")
    for (level,index),r in zip(itertools.product(range(8),range(3)),t["benchmark"]):
        arg=str([1,0,0][index])
        fmt="UE_BUILD_"+["SHIPPING","TEST","DEBUG"][index]+": %d"
        cols=[fmt,arg,str(125+index),"4"] if level>=4 else ["-"]*4
        require(list(r.values())==[str(level),hex(0x1a95c1a0+48*index),str(index),*cols],r)
    require([tuple(r[k] for k in ("major","minor","patch","cl","branch")) for r in t["engine"]]
            ==[("4","24",p,"0","++UE4+Release-4.24") for p in ("2","0")],"version")
    require(as_rows(t["sections"])==[
        (".rodata","0x1553900","39687838","b2c41ff738911a3a76eef3cfc53fd6209da4da44f9212686ee2e15e9806a18a4","1"),
        (".text","0x7e7bdd0","331538936","497b61af4cf67ce5ec79c13909d201a02ba171d01f81e68dda31ddd8ae54e26f","1")],"sections")

def positions(t):
    import struct
    def bits(v):
        return struct.pack(">f",v).hex()
    def f(x):
        return struct.unpack(">f",struct.pack(">f",x))[0]
    near=[struct.unpack(">f",bytes.fromhex(b))[0] for b in ("3c23d709","3c23d70a","3c23d70b")]
    prev,equal,post=near
    inputs=[
        ("same",0,0,0),("below",prev,0,0),("equal",equal,0,0),("above",post,0,0),("minus",-post,0,0),
        ("height",0,0,post),("heightEqual",0,0,equal),("lateral",0,-post,0),
        ("xy",.008,.008,0),("xyz",.006,.006,.006),("near3",.005,.005,.005),("far",20,-10,60)]
    pairs=[(0,0),(97,96),(97,97),(4294967295,4294967295)]
    rows=[]
    for start,case,turn,(req,got) in itertools.product((5,9),inputs,BITS,pairs):
        name,*xyz=case
        x,y,z=[f(f(v)**2)for v in xyz]
        dist=f(f(x+y)+z)
        ok=start==9 and req!=0 and req==got
        final=1 if dist>f(.0001) else 4
        observed=(4,bits(dist),"38d1b717",final,2,2) if ok else (0,"-","-",start,1,-1)
        rows.append(tuple(map(str,(start,name,*map(bits,xyz),turn,req,got,*observed))))
    require(as_rows(t["pose"])==rows,"pose branch")

def rounds(t):
    runs=[]
    for track,delay,mode in itertools.product(("turn","move"),(0,1,2),(0,2,4)):
        state,counter=4,-1
        pending=timers=cursor=views=request=recorded=0
        for i in range((delay+4)*(3 if track=="turn" else 2)):
            before=state
            registered=callback="-"
            reply=compare=append=step=0
            cycle,stage=divmod(i,delay+4)
            if stage==delay+2:
                if timers and (mode==4 or cycle==0):
                    callback="0x930c050" if mode==4 else "0x930bda0"
                    request=17+cycle
                reply=117+cycle
            elif stage==delay+3:
                reply=17+cycle
            if reply:
                recorded=reply
            if before==4:
                if mode==0:
                    state,counter,append=5,delay,1
                    stores="0x92e6e18@272|0x92dc4b0@24"
                elif mode==2:
                    state,pending=8,0
                    stores="0x92dc4b0@24|0x92e6e00@20"
                else:
                    state,counter,pending=9,delay,0
                    stores="0x92dbaec@20|0x92dbaf0@272|0x92dc4b0@24"
            elif before==5:
                counter-=1
                stores="0x92dbbb8@272"
            elif before==8:
                stores=""
                if not pending:
                    registered="0x930bda0"
                    pending,recorded=1,0
                    stores="0x92e72d4@284|0x92e72d8@20"
                elif recorded==request and request:
                    state,counter,append,request,recorded=5,delay,1,0,0
                    stores="0x92e7464@280|0x92e7478@272|0x92dc4b0@24"
            elif before==9:
                expired=counter<=0
                counter-=1
                stores="0x92e6f0c@272"
                if expired and not pending:
                    registered="0x930c050"
                    pending,recorded=1,0
                    stores+="|0x92e6f24@284|0x92e6f28@20"
                elif expired and request and recorded==request:
                    counter,step,request,recorded=delay,1,0,0
                    cursor+=1
                    compare=int(cursor<3)
                    state=6 if not compare else 1 if track=="move" and cursor==2 else 4
                    stores+="|0x92e70b8@280|0x92e70bc@272|0x92e7118@48|0x92dc4b0@24"
            else:
                raise ValueError("Unexpected input state")
            timers+=int(registered!="-")
            views+=append
            item=(track,delay,mode,i+1,before,registered,callback,reply,timers,state,cursor,counter,pending,
                  request,recorded,views,compare,append,step,append,stores)
            runs.append(tuple(map(str,item)))
    require(as_rows(t["round"])==runs,"continuous rounds")
    require(sum(row["before"]=="5" for row in t["round"])==114,"ordinary rounds")
    require(sum(row["step"]=="1" for row in t["round"])==15,"advances")

def switches(t):
    names="_WITH_EDITOR PLATFORM_ANDROID DFHD_LUA DFCONSOLE_LUA PLATFORM_GEN9 REGION_CN BUILD_REGION_CN UE_BUILD_SHIPPING".split()
    sites=[0x10efbcf8,0x10efbd14,0x10efbd48,0x10efbd68,0x10efbd84,0x10efbda0,0x10efbdbc,0x10efbdd8]
    keys=[0x1e37c1e,0x195d6ad,0x164fd3e,0x1d9c289,0x2140ccf,0x200c286,0x1f713b7,0x1a960f7]
    rows=[]
    for hd,other,console in itertools.product(BITS,repeat=3):
        values=[0,1,hd|other,console,0,1,1,1]
        for i,name in enumerate(names):
            row=(hd,other,console,hex(sites[i]),hex(keys[i]),name,1 if i in (5,6) else 19,values[i])
            rows.append(tuple(map(str,row)))
    require(as_rows(t["lua"])==rows,"exported flags")
    rows=[]
    for inputs in itertools.product(BITS,BITS,BITS,(2,3),BITS,BITS,BITS):
        ready,disable,named,verbosity,collect,hd,c=inputs
        support=int(not (ready and disable))
        warn=int(not support and verbosity>=3)
        rows.append(tuple(map(str,(*inputs,support,named,6*support,warn,0,5,1,c-1))))
    require(as_rows(t["thread"])==rows,"threading and viewport")

def source(t):
    digests={0:set(),1:set()}
    for values,r in zip(itertools.product(("SHIPPING","TEST","DEVELOPMENT"),BITS,BITS,BITS),t["gr"]):
        build,force,named,allow=values
        stats=int(not named and (force or build=="DEVELOPMENT"))
        gpu=int(stats and build!="SHIPPING")
        profile=int(allow or build=="DEVELOPMENT")
        expected=[*values,stats,gpu,profile,1,1,1-stats,stats,stats,stats,stats,stats,1]
        require(list(r.values())[:-1]==list(map(str,expected)),r)
        require(len(bytes.fromhex(r["digest"]))==32,r)
        digests[stats].add(r["digest"])
    require(len(digests[0])==len(digests[1])==1 and digests[0]!=digests[1],"conditional forms")
    lit={r["name"]:list(map(int,list(r.values())[1:]))for r in t["literals"]}
    require(len(lit)==len(t["literals"]),"literal keys")
    for key in ["STATGROUP_"+x for x in GROUPS+["Physics","RHI","SceneMemory","TextureGroup"]]+["FThreadStats","StatsThread","TEST_Missing_937","STAT_FrameTime"]:
        require(lit[key]==[0]*6,key)
    for key,cnt,nul in [("STATGROUP_",1,0),("STAT_",13,1),("STATGROUP_None",1,1),
                        ("-nodisplay",6,6),("r.GPUStatsEnabled",1,0),("r.GPUStatsEnabled 1",1,1)]:
        require(lit[key]==[0,0,cnt,nul,0,0],key)
    require(sorted(r["text"] for r in t["names"] if r["match"]=="-nodisplay")==sorted(COMMANDS),"suffixes")
    entry=lambda a:[r["name"]for r in t["uses"]if r["entry"]==a]
    require(entry("0x9262e08")==COMMANDS,"batch list")
    require(len(entry("0x19a5f6f4"))==10 and all(n.startswith("r.ProfileGPU.") for n in entry("0x19a5f6f4")),"GPU variables")
    require(len(entry("0x12152950"))==11 and {"STAT_Unit","STAT_FPS"}<=set(entry("0x12152950")),"engine stats")
    require(entry("0x14a1188c")==["r.GPUStatsEnabled 1"]*2+["stat GPU"]*2,"other module")

def output(t):
    setup=["m.StopAISpawn 1","r.SpringArmTickEnable 0","r.Mobile.ShadowCacheEnable 0","t.MaxFPS -1","r.LuaCatchAsyncLoadingFlush 0"]
    records=[]
    for fixture in ("absent","stale","inactive","valid","warm"):
        ok=fixture in ("valid","warm")
        for path,entry in (("setup","0x92dc610"),("batch","0x933e950"),("single","0x933dacc")):
            if path=="batch":
                seq=[("0x92ee2d8","player",s,0) for s in COMMANDS]+[("0x92ee348","player",setup[0],1),("0x92ee3b4","world",setup[1],0)]
                if not ok:seq=seq[-1:]
            elif not ok:seq=[("-","-","-",-1)]
            elif path=="single":seq=[("0x92ee5a8","player",COMMANDS[0],1)]
            else:seq=[("0x92dc"+a,"player",s,0)for a,s in zip(["9d8","a4c","ac8","b44","bc0"],setup)]
            for i,(call,sink,cmd,bit)in enumerate(seq):
                records.append((fixture,path,entry,str(i),call,sink,cmd,str(bit)))
    require(records==as_rows(t["issue"]),"issued commands")
    seq=COMMANDS*2+["stat "+x for x in GROUPS]+["stat "+x+"+ -nodisplay" for x in GROUPS]
    seq+=["stat Unit","STAT STATGROUP_Unit","stat FPS","stat TEST_Missing_937","stat SceneRendering","stat STATGROUP_None","stat","budget SceneRendering","statx SceneRendering"]+[COMMANDS[1]]*2
    records=[]
    for bound in ["active","unbound","not_current","other_game"]:
        visible=[]
        for i,cmd in enumerate(seq):
            words=cmd.split()
            before=",".join(visible) or "-"
            token=name=target=action="-"
            trace=[]
            if words[0].lower()=="budget":
                trace.append("budget")
            if words[0].lower()=="stat" and len(words)>1:
                trace.append("parse")
                token=words[1].rstrip("+")
                if token=="STATGROUP_None":
                    target="0x1ac99d08"
                    if bound!="unbound":
                        action="clear"
                        visible.clear()
                else:
                    trace.append("prefix")
                    if bound!="unbound":
                        trace.append("check")
                        name=token.removeprefix("STATGROUP_")
                        add=bound=="active" and name not in visible
                        target="0x1ac99c98" if add else "0x1ac99cd0"
                        if bound=="active":
                            action="add" if add else "remove"
                            visible.append(name) if add else visible.remove(name)
            trace.append("false")
            records.append((str(i),bound,cmd,token,name,target,action,before,",".join(visible) or "-","0","|".join(trace)))
    require(records==as_rows(t["receive"]),"receiver")

def to_s32(i):
    return ((i+2**31)%2**32)-2**31

def expected_step(path,names,counter,pose,matched,seeded):
    state=int(path) if path.isdigit() else 5
    cursor,dump_index,left=1,0,to_s32(counter-1)
    events={"5":"rt","9":"pix","12":"detail","dump":"dump","reflect":"reflect"}[path]
    reads={12,24,272,288}
    writes={272,288,464}
    store={"5":"0x92dbbb8","9":"0x92e6f0c","12":"0x92e86f8","reflect":"0x933da48"}.get(path)
    stores=[f"{store}@272={left}"] if store else []
    if path=="dump":
        left=counter
        reads=writes=set()
    if path=="reflect":
        reads=writes={272}
    if path=="9" and counter<=0:
        reads.update([20,280,284])
        if matched:
            reads.update([4,40,48])
            writes.update([24,48,280])
            cursor,left=2,2
            events+="|filename|log|isDump|isEnd"
            if pose in ("same","far"):
                reads.add(32)
                events+="|isEnd|isNext|isEnd"
                state=4 if pose=="same" else 1
            else:
                reads.update([64,72])
                state=6 if pose=="last" else 11
                if state==6:events+="|isEnd"
            events+="|change"
            stores.extend(["0x92e70bc@272=2","0x92e7118@48=2",f"0x92dc4b0@24={state}"])
    if path=="12" and counter<=1:
        dump_index=1
        reads.update([40,48,72])
        writes.update([24,72])
        if pose.startswith("finished"):reads.add(64)
        state=11 if pose=="finishedMore" else 6
        events+="|isDump|isEnd"+("|restore" if state==6 else "")+"|change"
        stores.extend(["0x92e870c@72=1",f"0x92dc4b0@24={state}"])
    if state in (1,4,6,11):reads.update([384,428])
    fmt=lambda s:",".join(map(str,sorted(s))) or "-"
    return tuple(map(str,(path,names,counter,pose,matched,seeded,state,cursor,dump_index,left,
                         events,fmt(reads),fmt(writes),0,"|".join(stores) or "-")))

def matrix(t):
    rows=t["matrix"]
    args=itertools.product(["5","9","12","reflect","dump"],NAMES,COUNTERS,POSES+["finished","finishedMore"],BITS,BITS)
    cases={tuple(map(str,a)):expected_step(*a)for a in args if a[0]=="12" or not a[3].startswith("finished")}
    for line,r in enumerate(rows,2):
        item=tuple(r.values())
        require(item==cases.pop(item[:6],None),f"matrix.csv row {line} {item[:6]}")
    require(not cases,"missing matrix rows")
    counts=Counter((r["path"],r["state"])for r in rows)
    require(counts=={("5","5"):640,("9","9"):480,("9","1"):32,("9","4"):32,
                     ("9","6"):32,("9","11"):64,("12","12"):336,("12","11"):80,
                     ("12","6"):480,("reflect","5"):640,("dump","5"):640},"transitions")
    return dict(ordinary_5=counts["5","5"],pix_cursor_steps=sum(r["cursor"]=="2" for r in rows),
                detail_steps=sum(r["dumpIndex"]=="1"for r in rows),matrix_rows=len(rows))

def endings(t):
    fixtures=dict(noEntry=None,emptyValues=[],zero=[0.0],one=[9.5],several=[2.25,9.5,15.75],mixed=[0.0,12.5,-1.0])
    expected=[]
    for on,k,n in itertools.product(BITS,fixtures,(0,1,2,3,66)):
        values=fixtures[k]
        s=",".join(map(str,values or []))or "-"
        present=values is not None
        expected.append(tuple(map(str,(on,k,n,2-n,5,1,s,s,4+len(values) if present else 0,
                                       "192,200,208,224,232,244" if present else "200,244",0))))
    require(as_rows(t["print"])==expected,"print readback")
    expected=[]
    for on,path,c,values in itertools.product(BITS,(5,9),(0,1,2,60),(None,[9.5],[2.25,9.5,15.75])):
        s=",".join(map(str,values or []))or "-"
        before=[on,path,c,s,c+2]
        after=([5,5,"stop|end|save|change",7,1,-2,"-",0] if path==5 else
               [6,7,"end|savePix|change|print",7,2,2,s,4+len(values) if values else 0])
        expected.append(tuple(map(str,before+after)))
    require(as_rows(t["end"])==expected,"end vs stop")

def secondary(t):
    rows=t["othercmd"]
    require([(r["segment"],r["bit"],r["command"])for r in rows if r["command"]=="-" or "GPU" in r["command"]]==[
        ("begin","0","-"),("end","0","-"),("begin","1","r.GPUStatsEnabled 1"),("begin","1","stat GPU"),("end","1","stat GPU")],"comparison commands")
    groups=[("952","0x14a14954","Postprocessing","0x14a133a4"),("1008","0x14a14954","SlateUI","0x14a135b0"),
            ("976","0x14a14778","default","0x14a144d0"),("1032","0x14a14778","default","0x14a14660")]
    expected=[(str(n),*g,"0.0","-19.0") for n in range(1,102) for g in groups]
    require(as_rows(t["otherreads"])==expected,"readers")
    expected=[]
    for name,source in [("asCollected",[0.0]*101),("uniform",[6.25]*101),("ladder",list(map(float,range(1,102))))]:
        selected=sorted(source,reverse=True)[10:30]
        values=[v for v in selected if v!=0]
        for g,dst in zip(groups,(968,1024,992,1048)):
            expected.append((name,g[0],str(dst),str(len(values)),str(selected[0]),str(selected[-1]),
                             str(sum(values)/len(values)) if values else "NaN"))
    require(as_rows(t["otherreduce"])==expected,"reduction controls")

def structural(t):
    require(Counter(r["scope"] for r in t["roots"])=={"method":58,"lifecycle":3,"dispatch":13},"scope")
    count=Counter((r["scope"],r["method"])for r in t["members"])
    for r in t["roots"]:
        require(count[r["scope"],r["method"]]==int(r["records"]),r)
    activity=lambda field:{(r["method"],r["mode"])for r in t["members"] if r["member"]==field and r["method"]!="dtor"}
    for field in ("ProfileGPUTickCnt","GPUTimeThreshold"):
        require(activity(field)=={("ctor","W")},field)
    require(activity("MapStatValues")=={("PrintStatValues","R"),("PrintStatValues","index"),("ctor","W")},"stat output map")
    for name in ("state5","CollectRenderThreadProfileData","DumpRenderThreadProfileData"):
        found=[(r["offset"],r["mode"])for r in t["members"]if r["method"]==name]
        require(found==([]if name.startswith("Dump")else [("272","R"),("272","W")]),name)
    cfg=[r for r in t["waitcfg"]if r["configOffset"]!="-"]
    require(len(cfg)==1 and (cfg[0]["pc"],cfg[0]["configOffset"],cfg[0]["mode"])==("0x92da340","184","R"),"wait config")
    paths={r["path"]:r for r in t["paths"]}
    require(set(paths)=={"inline5","collect","dump","named","post"},"path inventory")
    for tag,rec in paths.items():
        arms=[r for r in t["branches"]if r["path"]==tag]
        require(rec["nonGuardCalls"]=="0" and rec["objectOps"]==("2" if tag in ("inline5","collect") else "0"),rec)
        require(sum(r["kind"]=="dispatch" for r in arms)==int(rec["dispatchSites"])==(3 if tag=="inline5" else 2),tag)
        require(sum(r["kind"]=="return"for r in arms)==1 and all(r["kind"]!="call" for r in arms),tag)
        require(0<int(rec["respectingZero"])<=int(rec["noDispatch"])<=int(rec["syntacticReturns"]),rec)
    def at(address):return next(r["instruction"]for r in t["branches"]if int(r["pc"],16)==address)
    for start in (0x92dbbb0,0x933da40):
        require([at(start+i)for i in (0,4,8)]==["ldr w9,[x19,272]","sub w9,w9,1","str w9,[x19,272]"],hex(start))
        require(at(start+12).startswith("cbz w8,"),hex(start+12))
    require(at(0x92e6f08)=="cmp w8,0" and at(0x92e6f10).startswith("b.gt ") and
            at(0x92e86f4)=="subs w8,w8,1" and at(0x92e86fc).startswith("b.gt "),"other branches")
    anchors={int(r["site"],16):r for r in t["anchors"]}
    require(len(anchors)==len(t["anchors"]),"repeated anchor")
    for a,b in [(0x1efd6940,0x196696d8),(0x19669a94,0x1e8f17b0),(0x1e8f17c0,0x10d73ed4),
                (0x1eb53810,0xaf84364),(0x1bd6a960,0x933d9c4),(0x1bd6a870,0x933d90c),
                (0x92ee440,0x9262e08),(0x92dbc08,0x92e75bc),(0x92e6e1c,0x92dc254),
                (0x92e747c,0x92dc254),(0x92e7144,0x92ed8c0),(0x14a13364,0x14a14954),
                (0x14a14490,0x14a14778),(0x1d4f44d0,0x14a1188c),(0x1d4f44d8,0x14a1258c)]:
        require(anchors[a]["target"]==hex(b),hex(a))
    require(anchors[0x10d73f3c]["label"]=="mov w0,wzr","exec result")
    require(anchors[0x92e7118]["label"]=="str w8,[x19,48]" and anchors[0x92e870c]["label"]=="str w8,[x19,72]","cursor distinction")

def fingerprint(t):
    data=json.dumps(t,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()

def verify(t):
    require(set(t)==set(SIZES),"files")
    for k,n in SIZES.items():require(len(t[k])==n,k)
    stamp(t)
    switches(t)
    positions(t)
    rounds(t)
    source(t)
    output(t)
    steps=matrix(t)
    endings(t)
    secondary(t)
    structural(t)
    return dict(tables=len(t),rows=sum(SIZES.values()),native="Shipping",engine="4.24.2",
                round_ticks=len(t["round"]),pose_cases=len(t["pose"]),
                thread_cases=len(t["thread"]),receiver=len(t["receive"]),other_zero_reads=len(t["otherreads"]),
                print_cases=len(t["print"]),finish_cases=len(t["end"]),**steps,sha256=fingerprint(t))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir",type=Path,default=HERE,help="folder containing shipping/ or the CSV files")
    args=parser.parse_args()
    report=verify(read(args.dir))
    print(json.dumps(report,indent=2))
    require(report["sha256"]=="4072e54202cc2dcfe93188e3403e429a223ac87136c230b0016103430366fe4f","canonical content")

if __name__=="__main__":
    main()
