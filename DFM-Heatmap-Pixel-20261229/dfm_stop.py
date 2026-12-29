"""独立复算这批实验的分发条件。只读取包内的本地证据。"""
import csv, itertools, json, hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime
from dfm_p0 import state5
from dfm_relay import read, replay
ROOT = Path(__file__).resolve().parent

def select_type(capture_present, profile_type):
    """只接收已经解析的命中位和整数，返回本段发出的命令值及对应类型。"""
    command = 1 if not capture_present else profile_type if profile_type in (3, 4, 5) else None
    return command, None if command is None else command - 1

def path_name(area, quality, clock):
    """类型 0、3 的候选文件名。clock 是客户端解释后的日期时间。"""
    return f'MapAnalyse_{area}_{quality}-{clock.year}-{clock:%m-%d-%H}.json'

def outcome(mode, typ, enabled, row, config, regions, counter, level):
    """限定首个区域、关闭可选分发、已有对象，状态 5 普通更新已放行。"""
    if mode not in ('tick','last','stop') or typ not in range(5) or regions not in (1,2):
        raise ValueError('输入超出已验证的实验范围')
    state, chain, success = 5, [], False
    if mode == 'tick':
        counter = state5(counter,1,cursor=4)['counter']
        chain.append('decrement')
    if mode == 'stop':
        chain.append('stop')
    if mode == 'last' or (mode == 'stop' and config):
        chain += ['end',{1:'pso',4:'pix'}.get(typ,'save')]
        if enabled and row and typ in (0,2,3):
            chain.append('image')
        if regions == 2:
            state = 0
            chain.append('area')
        else:
            state = 7
            success = level >= 6
        chain.append('transition')
    if mode == 'last':
        chain.append('print')
    if mode == 'stop':
        chain += ['destructor','free']
    return [state,4,counter,int(mode!='stop'),int(success),','.join(chain)]

def verify():
    expected=set()
    for c in itertools.product(('tick','last','stop'),range(5),range(2),range(2),range(2),(1,2)):
        expected.update(('counter',*c,k,0) for k in (2,0,-4))
        expected.update(('log',*c,-4,k) for k in (0,3,4,5,6,7))
    counts, entries = Counter(), Counter()
    with (ROOT/'DFM-stop-comparison.csv').open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f)
        if len(next(r))!=15:raise ValueError('表头不匹配')
        for num,row in enumerate(r,2):
            batch,mode=row[:2]
            key=(batch,mode,*map(int,row[2:9]))
            if key not in expected:raise ValueError(f'第 {num} 行重复或超出测试范围')
            expected.remove(key)
            obs=[*map(int,row[9:14]),row[14]]
            if outcome(*key[1:])!=obs:raise ValueError(f'第 {num} 行与指令实测不符')
            counts[batch]+=1
            image='image' in obs[-1].split(',')
            if batch=='counter':entries[mode]+=int(image)
            if batch=='log' and obs[4]:
                counts['success']+=1
                counts['success_without_image']+=int(not image)
    if expected:raise ValueError('实验矩阵缺行')
    data=read('relay-collision.json')
    png=ROOT/'Memory-native-lab.png'
    source=data['cases'][0]
    value=replay(source,png)['full']
    sha=hashlib.sha256(png.read_bytes()).hexdigest()
    paths=[]
    for ticks,time in [(0,'01:00:00'),(2,'01:59:59'),(3,'02:00:00')]:
        clock=datetime.fromisoformat('2026-12-29T'+time)
        name=path_name('Lab',2,clock)
        counter=state5(2,ticks,cursor=4)['counter']
        line=next(l for l in (ROOT/'stop-verify.log').read_text('utf8').splitlines() if 'OK same object' in l and time in l)
        if not all(t in line for t in (sha,name,f'Counter {counter} path',"('draw', 5)","('transition', 7)",'4/12 unchanged')):
            raise ValueError(time+' 记录不符')
        paths.append(name)
    return dict(counts=dict(counts),image_entries=dict(entries),pixel_200_200=value,paths=paths,png=sha)

if __name__=='__main__':
    print(json.dumps(verify(),ensure_ascii=False,indent=2))

