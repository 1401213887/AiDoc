"""DFM 1.201.37119.49 offline experiments. Synthetic data only. See p0-input.json."""
import argparse, csv, json, math
from pathlib import Path
import numpy as np
from dfm_pixel import F, finite, palette, reading, HERE

def u32(n):
    return reading(n, 'u32')

def i32(n):
    return (n+2**31)%2**32-2**31

def millis(ticks):
    return float(F((float(F(1e-6))*1000.)*u32(ticks)))

def rt_time(previous,begin,end,waits):
    if len(waits)!=3:
        raise ValueError('需要 3 项附加计数')
    delta=(u32(end)-u32(previous))%2**32
    exclude=(end-u32(begin)+sum(map(u32,waits)))%2**32
    ticks=delta-exclude if delta>exclude else delta
    return dict(elapsed=delta,exclude=exclude,subtracted=delta>exclude,ticks=ticks,ms=millis(ticks))

def gl_time(slots,current,issued,frequency):
    """Only valid timer resources, successful enable and frozen query availability.
    The final slot may require polling. 'None' stays unavailable for the entire call.
    """
    if len(slots)!=4 or not 0<=u32(current)<4 or u32(issued)>4 or not reading(frequency,'u64'):
        raise ValueError('仅支持四槽、正频率的计时示例')
    path=[]
    for i in range(issued):
        slot=(current-i)%4
        path.append(slot)
        a,b=slots[slot]
        if a is None or b is None:
            continue
        delta=reading(b,'u64')-reading(a,'u64')
        if delta>0:
            ticks=min(2147483647,int(F(float(delta)/float(frequency)/float(F(1e-6)))))
            return dict(path=path,chosen=slot,delta=delta,ticks=ticks,ms=millis(ticks))
    return dict(path=path,chosen=None,delta=0,ticks=0,ms=0.)

def state5(soc,ticks,cursor=7,stop=0,step=0,capture=-1):
    """Constant controls. Assumes valid config and default dispatch, just entered state 5."""
    for n in (soc,cursor,stop,step,capture):
        reading(n,'i32')
    count=0 if stop==1 and step<1 else u32(ticks)
    return dict(state=5,counter=i32(soc-count),admitted=i32(count),
                cursor=capture if count and capture>0 else cursor,step=step,
                first=[i32(soc-i) for i in range(min(count,4)+1)])

def stat_value(counts,filters,exact):
    """Use canonical FName spellings at input. No UE name interning in this program."""
    if any(not isinstance(x,int) or isinstance(x,bool) or not -2**63<=x<2**63 for x in counts.values()):
        raise ValueError('统计值须为 int64')
    if exact:
        return next((counts[t] for t in reversed(filters) if t in counts),0)
    lower=str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')
    folded=tuple(t.translate(lower) for t in filters if t)
    raw=sum(v for k,v in counts.items() if k.translate(lower).startswith(folded))
    return (raw+2**63)%2**64-2**63

def classes(counts):
    with (HERE/'DFM-stat-rules.csv').open(encoding='utf-8-sig',newline='') as f:
        return {r['StatDesName']:stat_value(counts,r['FilterClassNames'].split('|'),
                                           bool(int(r['bCheckequal']))) for r in csv.DictReader(f)}

def scalar(n):
    return float(n) if math.isfinite(n) else str(n)

def ratios(value,reference):
    v=finite(value)
    r=finite(reference)
    with np.errstate(all='ignore'):
        ratio=F(v/r)
        over=F(F(v-r)/r)
    return dict(ratio=scalar(ratio),exceeded=scalar(over),reached=bool(over<=0))

def pixel(value,reference,kind='mobile',gradient=False):
    v=finite(value)
    if v<0:
        raise ValueError('该对照仅接收非负、已落点读数')
    rgba,ratio=palette([v],reference,kind,gradient)
    return dict(value=float(v),ratio=scalar(ratio[0]),RGBA='#'+rgba[0].tobytes().hex().upper())

def supplied_pair(pairs,reference,kind='mobile'):
    """All points are interior, land in the same pixel, and use a scale of one."""
    if not pairs or any(len(p)!=2 for p in pairs):
        raise ValueError('需要至少一对非负输出')
    return {key:pixel(component,reference,kind,True)
            for key,component in zip(['GPU','RT'],pairs[-1])}

def report(case):
    rt=rt_time(**case['rt'])
    gl=gl_time(**case['gl'])
    r=case['budget']
    k=case['palette']
    return dict(outer_RT=rt,outer_GPU=gl,default_state5=state5(**case['state5']),
                per_rule=classes(case['counts']),
                ordinary_from_supplied_inner=pixel(case['inner_GPUTime'],r,k),
                manual_copy_control=pixel(gl['ms'],r,k),
                single_metric_control=ratios(gl['ms'],r),
                default_special=supplied_pair([[0,0]],r,k),
                artificial_pairs_last_wins=supplied_pair(case['supplied_prediction_pairs'],r,k),
                limits='外层计时、分类、主视角与预测分别计算。复制与非零预测均为人工对照。')

if __name__=='__main__':
    p=argparse.ArgumentParser(description='复算 DFM P0 分段实验')
    p.add_argument('input',type=Path,nargs='?',default=HERE/'p0-input.json')
    print(json.dumps(report(json.loads(p.parse_args().input.read_text('utf-8-sig'))),
                     ensure_ascii=False,allow_nan=False,indent=2))
