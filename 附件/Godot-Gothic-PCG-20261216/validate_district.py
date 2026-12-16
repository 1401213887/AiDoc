"""Check the proposed district graph only. This does not check the 3D walkable surface."""
from pathlib import Path
import json, math
p=Path(__file__).parent
d=json.loads((p/'district.json').read_text('utf-8-sig'))
s={v['id']:v['pos'] for v in d['spaces']}
assert len(s)==len(d['spaces'])
xmin,zmin,xmax,zmax=d['bounds_xz']
assert all(xmin<=x<=xmax and zmin<=z<=zmax for x,y,z in s.values())
rule=d['routes']
def distances(unlocked):
    adj={key:[] for key in s}
    for a,b,t in d['links']:
        if not unlocked and {a,b}==set(rule['locked_edge']):continue
        adj[a].append(b);adj[b].append(a)
        if t not in ('lift','switchback_stair'):assert s[a][1]==s[b][1]
    distance={rule['spawn']:0}
    queue=[rule['spawn']]
    for src in queue:
        for nxt in adj[src]:
            if nxt not in distance:
                queue.append(nxt)
                distance[nxt]=distance[src]+1
    return distance
closed=distances(False);opened=distances(True)
assert len(closed)==len(opened)==len(s)
assert rule['goal'] in closed and rule['unlock_at'] in closed
assert closed['lift_upper']>opened['lift_upper']
t=d['stairs']
assert math.isclose(t['rises']*t['riser_m'],s['landing'][1]-s['steps'][1])
assert t['flight_clear_m']>=rule['min_clear_width_m']
print('spaces',len(s),'links',len(d['links']),'lift upper hops',closed['lift_upper'],'->',opened['lift_upper'],'height',t['rises']*t['riser_m'])

