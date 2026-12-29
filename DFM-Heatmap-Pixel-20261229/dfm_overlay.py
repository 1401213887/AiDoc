"""Separate optional branch after the heatmap color buffer. Arrays here use RGBA order."""
import numpy as np
F=np.float32
def lut():
    v=np.arange(256,dtype='f8')/255
    t=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4).astype('f4')
    # The measured 256-value lookup differs by one float32 unit for these indices.
    idx=[11,12,17,21,25,31,34,48,49,57,59,62,76,77,86,98,115,117,122,132,164,196,212,243,251]
    t[idx]=np.nextafter(t[idx],F(0))
    return t
def overlay(heat,background,factor):
    h=np.asarray(heat,dtype='u1');b=np.asarray(background,dtype='u1')
    if h.ndim!=3 or h.shape[2]!=4:raise ValueError('需要 RGBA 热力图')
    if b.shape==h.shape[:2]:
        b=np.stack([b,b,b,np.full_like(b,255)],axis=2)
    if b.shape!=h.shape:raise ValueError('底图尺寸需与热力图一致')
    if not np.isfinite(F(factor)):raise ValueError('混合系数必须有限')
    decode=lut();x=decode[h[...,:3]];y=decode[b[...,:3]]
    u=np.clip(x+(y-x)*F(factor),F(0),F(1))
    # Approximate powf with a double-precision power rounded to single.
    p=np.power(u.astype('f8'),float(F(1/2.4))).astype('f4')
    encoded=np.where(u<=F(.0031308),u*F(12.92),(p.astype('f8')*float(F(1.055))+float(F(-.055))).astype('f4'))
    rgba=np.empty_like(h);rgba[...,:3]=np.floor(encoded*F(255.999)).astype('u1');rgba[...,3]=255
    return np.where(np.any(h!=0,axis=-1,keepdims=True),rgba,b)
def crop_bounds(world_box,point_box,size):
    """Bounds only. Caller must skip this operation for the no-background path."""
    lo,hi=np.asarray(world_box,dtype='f4')
    a,b=np.asarray(point_box,dtype='f4')
    if np.any(hi<=lo) or np.any(b<=a) or min(size)<=0:raise ValueError('无有效范围')
    half=(b-a)*F(.5)
    center=a+half
    span=half+half
    delta=(center-span)-lo
    upper=delta+((center+span)-(center-span))
    left=np.maximum(0,np.floor((delta/(hi-lo))*np.array(size,'f4')).astype('i4'))
    right=np.minimum(np.array(size,'i4'),np.ceil((upper/(hi-lo))*np.array(size,'f4')).astype('i4'))
    if np.any(left>=right):raise ValueError('无有效裁切交集')
    return tuple(int(v) for v in [*left,*right])

