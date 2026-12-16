shader_type sky;
float hash(vec2 p) {
    vec3 t=fract(p.xyx*vec3(.1031,.1030,.0973));
    t+=dot(t,t.yzx+33.33);
    return fract((t.x+t.y)*t.z);
}
float noise2(vec2 p){
    vec2 f=fract(p),i=floor(p);
    f=f*f*(3.0-2.0*f);
    return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.)),f.x),f.y);
}
float cloud(vec2 p) {
    float s=0.0,a=.56;
    for(int j=0;j<6;++j){
        s+=a*noise2(p);
        p=mat2(vec2(1.65,-1.14),vec2(1.14,1.65))*p+12.2;
        a*=.49;
    }
    return s;
}
void sky(){
    vec3 d=EYEDIR;
    float h=max(0.0,d.y);
    vec3 sun=normalize(vec3(-.29,.238,-1.));
    float dist=length(d-sun);
    vec2 coord = d.xz/(h+.11)*1.35;
    float cl=cloud(coord+3.0*cloud(coord*.45));
    float light=exp(-dist*3.4);
    vec3 amber=vec3(1.0,.61,.22);
    vec3 haze=vec3(.46,.52,.481);
    vec3 color=mix(haze,vec3(.076,.168,.217),smoothstep(0.,.65,h));
    color+=amber*(0.68*light+exp(-dist*12.0)*2.);
    vec3 clouds=mix(vec3(.032,.075,.089),vec3(.34,.34,.26),cl);
    color=mix(color,clouds+.35*light*amber,smoothstep(.37,.69,cl)*smoothstep(.01,.23,h)*.92);
    color+=amber*(1.55*exp(-dist*10.)+5.*(1.-smoothstep(.028,.032,dist)))*(1.0-smoothstep(.41,.85,cl));
    COLOR=color*.77;
}

