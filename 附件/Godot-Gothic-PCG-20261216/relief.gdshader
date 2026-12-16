shader_type spatial;
render_mode world_vertex_coords;
varying vec3 p;
varying vec3 n;
uniform bool clay = false;
uniform bool floor_mat = false;
float hash(vec3 v) {
    v = fract(v * vec3(.1031,.1030,.0973));
    v += dot(v, v.yxz+33.33);
    return fract((v.x+v.y)*v.z);
}
float noise3(vec3 p0) {
    vec3 f=fract(p0),i=floor(p0);
    f=f*f*(3.-2.*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
               mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1)),f.x),f.y),f.z);
}
void vertex(){
    p=VERTEX;
    n=NORMAL;
}
void fragment() {
    vec3 v=p;
    float rough=noise3(v*30.);
    float grit=noise3(v*118.);
    float grit2=noise3(v*370.);
    float c=noise3(v*3.+rough*.22);
    float veining=noise3(v*vec3(2.,9.,2.)+c*2.);
    float longmark=noise3(v*vec3(8.,.81,8.)+rough*.46);
    float patina=noise3(v*1.81+rough*.72)+c*.21+longmark*.48;
    float wet=1.-smoothstep(.25,2.9,v.y+c+.41*rough);
    float pore=smoothstep(.65,.89,1.-grit*.79-grit2*.21);
    float strength=rough*.23+c*.36+grit*.16+grit2*.13+veining*.12;
    float moss=smoothstep(1.07,1.49,patina+wet*.25+max(n.y,0.)*.17);
    vec3 raw=mix(vec3(.029,.032,.029), vec3(.328,.311,.278),strength);
    vec3 rock=raw*mix(.46,1.12,longmark)*(.66+.64*veining)*mix(.98,.51,wet);
    rock=mix(rock,vec3(.069,.084,.028)*(.45+grit+grit2*.38),moss*.91);
    rock*=1.03-.43*pore;
    float height=rough*.00097+(grit-pore)*.00042+grit2*.00019+veining*.00163;
    if(floor_mat){
        vec2 uv=v.xz*vec2(.97,1.62);
        uv.x+=floor(uv.y)*.5;
        vec2 rim=abs(fract(uv+.012*rough)-.5);
        float joint=smoothstep(.461,.497,max(rim.x,rim.y));
        height-=joint*.009;
        rock*=mix(.47,.19,joint)*(.73+.48*hash(vec3(floor(uv),1.)));
    } else {
        rock*=COLOR.rgb;
    }
    vec3 dp1=dFdx(VERTEX),dp2=dFdy(VERTEX);
    vec3 R1=cross(dp2,NORMAL),R2=cross(NORMAL,dp1);
    float det=dot(dp1,R1);
    vec3 grad=sign(det)*(dFdx(height)*R1+dFdy(height)*R2);
    vec3 modnormal=normalize(max(1e-10,abs(det))*NORMAL-grad);
    ALBEDO=clay?vec3(.247,.234,.217):rock;
    ROUGHNESS=clay?.91:clamp(.68+strength*.27-wet*.19,.33,.98);
    if(!clay){NORMAL=modnormal;}
}
