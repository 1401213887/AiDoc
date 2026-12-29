"""Analyse a decoded report record, without assuming a disk container or an upload schema."""
from dfm_pixel import fields,reading,finite,getvalue

def single_view(obj):
    """Reproduce fixed numeric keys and optional capture names, given an already typed object."""
    if not obj['DetailInfos']:return {}
    view=obj['DetailInfos'][0]
    out={}
    for key,(kind,dtype) in fields.items():
        src=obj if kind=='位置' else view
        # Numeric fields are passed to a JSON number writer as doubles.
        out[key]=float(reading(src[key],dtype))
    for key in ('CameraPitch','CameraYaw'):out[key]=float(finite(view[key]))
    for key in ('GPUCaptureFile','ProfileGPUFile'):
        if view.get(key):out[key]=view[key]
    return out

def point(obj,xy=None):
    """For known finite, in-range fixed fields only. Missing values remain missing."""
    if 'DetailInfos' in obj:
        xy=[obj['X'],obj['Y']]
        views=obj['DetailInfos']
    else:
        if xy is None:raise ValueError('平铺记录需另给 XY。缺少其他朝向时无法恢复峰值')
        views=[obj]
    def get_fields(src,scope):
        selected={}
        for name,(kind,dtype) in fields.items():
            if scope==kind and name in src:
                v=src[name]
                if dtype!='f32':
                    if int(v)!=v:raise ValueError('请提供整数计数')
                    v=int(v)
                val=reading(v,dtype)
                selected[name]=float(val) if dtype=='f32' else val
        return selected
    return dict(xy=xy,position=get_fields(obj,'位置'),views=[get_fields(v,'视角') for v in views])

if __name__=='__main__':
    import json
    from dfm_pixel import HERE,palette
    demo=json.loads((HERE/'report-example.json').read_text(encoding='utf8'))
    assert single_view(demo['nested'])==demo['flat']
    for key,xy in [('nested',None),('flat',[100,100])]:
        v=getvalue(point(demo[key],xy),'BasePassDrawCallNum')
        rgba,ratio=palette([v],300)
        print(key,float(v),float(ratio[0]),'#'+bytes(rgba[0]).hex().upper())

