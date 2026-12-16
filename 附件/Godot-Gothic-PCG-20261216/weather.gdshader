shader_type spatial;
render_mode world_vertex_coords, cull_disabled;
varying vec3 pos;
varying vec3 norm;
uniform int kind=0;
float hash(vec2 p){
    vec3 t=fract(p.xyx*vec3(.1031,.1030,.0973));
    t+=dot(t,t.yzx+33.33);
    return fract((t.x+t.y)*t.z);
}
float noise2(vec2 p){
    vec2 f=fract(p),i=floor(p);
    f=f*f*(3.0-2.0*f);
    return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.)),f.x),f.y);
}
void vertex(){
    pos=VERTEX;
    norm=NORMAL;
}
void fragment(){
    vec3 a=abs(norm);
    vec2 uv = a.y>.69 ? pos.xz : vec2((a.x>a.z ? pos.z:pos.x),pos.y);
    vec2 p=uv+pos.y*.001;
    float broad=noise2(p*.62);
    float medium=noise2(p*3.5);
    float fine=noise2(p*21.);
    float micro=noise2(p*70.);
    float patches=broad*.4+medium*.31+fine*.18+micro*.11;
    vec3 stone=mix(vec3(.049,.052,.048),vec3(.37,.312,.225),patches);
    if (kind==1) stone=mix(vec3(.042,.049,.038),vec3(.185,.164,.118),patches);
    if (kind==2) stone=mix(vec3(.024,.04,.034),vec3(.195,.16,.055),smoothstep(.35,.88,patches));
    if (kind==3) stone=vec3(.066,.08,.071)*(.5+patches);
    if(kind==0 && a.y<.74){
        vec2 block=uv*vec2(1.2,2.7)+.016*(medium+fine);
        block.x+=floor(block.y)*.5;
        vec2 gap=abs(fract(block)-.5);
        float mortar=smoothstep(.447,.5,max(gap.x*1.025,gap.y));
        stone*=mix(.73,1.25,hash(floor(block)))*(1.-.53*mortar);
    }
    if(kind==0 || kind==1){
        float wet=1.-smoothstep(.1,2.45,pos.y+broad*.9);
        stone*=1.-.32*wet;
        stone=mix(stone,vec3(.075,.088,.034),smoothstep(.58,.84,patches)*(.4+wet*.53));
    }
    float grain=medium*.09+fine*.14+micro*.07;
    ALBEDO=stone*(.73+grain*1.5);
    ROUGHNESS=.83;
    NORMAL=normalize(NORMAL + vec3(dFdx(grain),dFdy(grain),0.)*1.8);
}
