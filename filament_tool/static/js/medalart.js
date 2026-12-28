// The medals (medals.js): what is on each of them, and how a flat drawing becomes a piece of metal to turn around.
// A medal is drawn three times at once: its color, its height and where it is metal (sheet). The engine makes two textures of that, the shader
// follows a ray for every pixel into the solid body between front and back. Sizes: -1 to 1, y downwards.
"use strict";
var Medals = {};
(() => {
let S=512;const TAU=Math.PI*2;
const FONT='ui-rounded,"SF Pro Rounded",-apple-system,system-ui,"Segoe UI",sans-serif';
const METAL={gold:[1,.76,.36],silver:[.9,.92,.95],copper:[.98,.58,.4],rose:[1,.68,.62],steel:[.55,.58,.64]};
// ---- shapes
const poly=(n,r=.94,rot=-Math.PI/2,k=.16)=>{const p=new Path2D(),v=[...Array(n)].map((_,i)=>[r*Math.cos(rot+i*TAU/n),r*Math.sin(rot+i*TAU/n)]);
 v.forEach((a,i)=>{const b=v[(i+1)%n],z=v[(i+n-1)%n],l=(p,q,t)=>[p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t],s=l(a,z,k),e=l(a,b,k);i?p.lineTo(...s):p.moveTo(...s);p.quadraticCurveTo(...a,...e)});p.closePath();return p};
const wave=(n,r,a)=>{const p=new Path2D();for(let i=0;i<=360;i++){const t=i*TAU/360,q=r+a*Math.cos(n*t);p[i?'lineTo':'moveTo'](q*Math.sin(t),-q*Math.cos(t))}p.closePath();return p};
const circ=(x=0,y=0,r=.94)=>{const p=new Path2D();p.arc(x,y,r,0,TAU);return p};
const rr=(x,y,w,h,r)=>{const p=new Path2D();p.roundRect(x,y,w,h,r);return p};
const svg=(d)=>new Path2D(d);
const shield=svg('M0-.95C.3-.8.55-.76.82-.76 .88-.1.7.6 0 .95-.7.6-.88-.1-.82-.76-.55-.76-.3-.8 0-.95Z');
const arch=svg('M-.62.93Q-.74.93-.74.81V-.22A.74.74 0 0 1 .74-.22V.81Q.74.93.62.93Z');
const kettle=svg('M-.36-.3C-.6-.75-.42-.95-.2-.95H.2C.42-.95.6-.75.36-.3 .72-.12.84.18.8.45 .76.75.56.93.4.93H-.4C-.56.93-.76.75-.8.45-.84.18-.72-.12-.36-.3Z');
const drop=svg('M0-.96C.35-.5.72-.12.72.27A.72.68 0 0 1-.72.27C-.72-.12-.35-.5 0-.96Z');
// A sheet draws the color, the height and the metal of a medal at the same time. There is only one, used again for every side: read it before the next
let pool=[];
function sheet(){if(pool[0]?.canvas.width!==S)pool=[0,0,0,0].map(()=>{const c=document.createElement('canvas');c.width=c.height=S;return c.getContext('2d',{willReadFrequently:true})});
 let i=0;const mk=()=>{const x=pool[i++];x.setTransform(1,0,0,1,0,0);x.clearRect(0,0,S,S);x.translate(S/2,S/2);x.scale(S/2.08,S/2.08);x.lineJoin=x.lineCap='round';x.textAlign='center';x.textBaseline='alphabetic';return x};
 const c=mk(),h=mk(),m=mk(),k=mk();
 const all=(f,o)=>{c.fillStyle=c.strokeStyle=o.c||'#fff';const g=Math.round((o.h??.8)*255);h.fillStyle=h.strokeStyle=`rgb(${g},${g},${g})`;m.fillStyle=m.strokeStyle=o.m===0?'#000':'#fff';[c,h,m].forEach(f)};
 const d={fill:(p,o={})=>all(x=>x.fill(p),o),line:(p,w,o={})=>all(x=>{x.lineWidth=w;x.stroke(p)},o),
 text:(t,x0,y0,s,o={})=>all(x=>{x.save();x.translate(x0,y0);x.scale(s/100,s/100);x.font=`${o.w||800} 100px ${FONT}`;const W=x.measureText(t).width*s/100;if(o.max&&W>o.max)x.scale(o.max/W,o.max/W);x.fillText(t,0,0);x.restore()},o),
 clip:(p,f)=>{[c,h,m].forEach(x=>{x.save();x.clip(p)});f();[c,h,m].forEach(x=>x.restore())},
 grad:(p,stops,o={},g=[0,-1,0,1])=>{const q=c.createLinearGradient(...g);stops.forEach((s,i)=>q.addColorStop(i/(stops.length-1),s));all(x=>{if(x===c)x.fillStyle=q;x.fill(p)},{m:0,h:.35,...o})},
 body:(p,stops,rim=.075)=>{k.fillStyle='#fff';k.fill(p);d.shape=p;d.rim=rim;d.grad(p,stops)},
 end:()=>{d.clip(d.shape,()=>d.line(d.shape,d.rim*2,{h:.95}))}};
 d.raw=[c,h,m,k];return d}
// ---- from the sheets to two textures: normal, height and outline; color (darker in the hollows) and metal. All of it on the graphics
// chip: on a plain http address Safari on the Mac runs such loops about twenty times slower. A value between two steps has 16 bits, in
// two channels, else the metal gets rings. Two box blurs after each other are one with these weights
const BS=`precision highp float;uniform sampler2D a,b,c;uniform vec4 r;uniform vec2 dir;uniform float mode,s,z;
vec2 pk(float v){v=floor(clamp(v,0.,1.)*65535.+.5);float h=floor(v/256.);return vec2(h,v-h*256.)/255.;}
float un(vec2 p){p=floor(p*255.+.5);return (p.x*256.+p.y)/65535.;}
vec2 get(vec2 u){if(mode<.5){float k=texture2D(b,u).a;return vec2(texture2D(a,u).r*k,k);}vec4 t=texture2D(a,u);return vec2(un(t.rg),un(t.ba));}
float w(float i,vec2 r){vec2 n=2.*r+1.;return max(0.,min(min(n.x,n.y),r.x+r.y+1.-i))/(n.x*n.y);}
float h(vec2 u){return un(texture2D(a,u).rg);}
void main(){vec2 u=gl_FragCoord.xy/s;float e=1./s;
 if(mode<1.5){vec2 o=vec2(0.);float m=max(r.x+r.y,r.z+r.w);for(int i=-36;i<=36;i++){float f=float(i);if(abs(f)>m)continue;o+=get(u+dir*f*e)*vec2(w(abs(f),r.xy),w(abs(f),r.zw));}gl_FragColor=vec4(pk(o.x),pk(o.y));return;}
 if(mode>4.5){gl_FragColor=texture2D(a,u).rrrr;return;}
 if(mode>3.5){float k=texture2D(a,vec2(1.-u.x,u.y)).a;gl_FragColor=vec4(.5,.5,k*.92,k);return;}
 vec4 t=texture2D(a,u);float k=un(t.ba),q=un(t.rg);if(k<=0.){gl_FragColor=vec4(0.);return;}
 if(mode<2.5){vec2 g=vec2(h(u+vec2(e,0.))-h(u-vec2(e,0.)),h(u+vec2(0.,e))-h(u-vec2(0.,e)))*9.*z;g*=127./sqrt(dot(g,g)+1.);gl_FragColor=vec4((127.52-g.x)/255.,(127.52+g.y)/255.,q,k);return;}
 gl_FragColor=vec4(texture2D(b,u).rgb*clamp(1.-(un(texture2D(c,u).rg)-q)*1.1,.45,1.06),1.);}`;
// ---- the shader
const VS='attribute vec2 a;varying vec2 v;void main(){v=a;gl_Position=vec4(a,0.,1.);}';
const FS=`precision highp float;varying vec2 v;uniform sampler2D fn,fc,bn,bc;uniform mat3 R;uniform vec3 tint;uniform float px,dim,sweep;
const float T=.08,H=.075;
vec2 uv(vec2 p){return vec2(p.x,-p.y)/2.08+.5;}
float box(float a,float w,float s){return smoothstep(w+s,w-s,abs(a));}
vec3 env(vec3 d){float t=d.y*.5+.5;vec3 c=mix(vec3(.05,.05,.06),vec3(.62,.64,.68),smoothstep(.12,.95,t));
 c+=vec3(2.6,2.55,2.45)*box(d.y-.72,.16,.1)*box(d.x+.1,.55,.2);
 c+=vec3(2.1,2.15,2.3)*box(d.x+.68-sweep,.09,.07)*box(d.y,.7,.2);
 c+=vec3(1.5,1.4,1.3)*box(d.x-.78-sweep,.06,.06)*box(d.y+.1,.6,.2);
 c+=vec3(.5,.42,.36)*box(d.y+.8,.12,.12);return c;}
bool inside(vec3 p){vec2 u=uv(p.xy);vec4 f=texture2D(fn,u);if(f.a<.5)return false;float b=texture2D(bn,vec2(1.-u.x,u.y)).b;return p.z<T+f.b*H&&p.z>-T-b*H;}
vec4 shade(vec2 s){vec3 ro=R*vec3(0.,0.,5.4),rd=normalize(R*vec3(s*1.17,-5.4));
 vec3 q=vec3(1.03,1.03,T+H+.002),i=1./rd,a=(-q-ro)*i,b=(q-ro)*i,lo=min(a,b),hi=max(a,b);float t0=max(max(lo.x,lo.y),lo.z),t1=min(min(hi.x,hi.y),hi.z);
 if(t0>=t1)return vec4(0.);
 float dt=(t1-t0)/64.,t=t0;bool hit=false;for(int k=0;k<65;k++){if(inside(ro+rd*t)){hit=true;break;}t+=dt;}
 if(!hit)return vec4(0.);
 float A=t-dt,B=t;for(int k=0;k<6;k++){float m=(A+B)*.5;if(inside(ro+rd*m))B=m;else A=m;}
 vec3 p=ro+rd*B;vec2 u=uv(p.xy);vec4 f=texture2D(fn,u),g=texture2D(bn,vec2(1.-u.x,u.y)),col;vec3 n;
 float zf=T+f.b*H,zb=-T-g.b*H;bool side=false;
 if(p.z>zf-.012){n=vec3(f.rg*2.-1.,0.);n.z=sqrt(max(.02,1.-dot(n.xy,n.xy)));n.xy+=p.xy*.17;col=texture2D(fc,u);}
 else if(p.z<zb+.012){n=vec3(g.rg*2.-1.,0.);n.x=-n.x;n.z=-sqrt(max(.02,1.-dot(n.xy,n.xy)));n.xy+=p.xy*.17;col=texture2D(bc,vec2(1.-u.x,u.y));}
 else{float e=.014;vec2 w=vec2(texture2D(fn,u-vec2(e,0.)).a-texture2D(fn,u+vec2(e,0.)).a,texture2D(fn,u+vec2(0.,e)).a-texture2D(fn,u-vec2(0.,e)).a);
  n=vec3(normalize(w+1e-5),0.);n.z=.42*sin(p.z*210.);col=vec4(1.);side=true;}
 n=normalize(n);
 vec3 N=n*R,D=rd*R;vec3 r=reflect(D,N);float fr=pow(1.-max(0.,dot(-D,N)),5.);
 vec3 L=normalize(vec3(-.45,.75,.6));float df=max(0.,dot(N,L));
 vec3 met=env(r)*mix(tint,vec3(1.),fr*.7)*1.02+tint*.05;
 vec3 al=pow(col.rgb,vec3(2.2));al=max(mix(vec3(dot(al,vec3(.3,.59,.11))),al,1.28),0.);vec3 ena=al*(.62+1.25*df)+max(env(r)-.35,0.)*(.07+.5*fr);
 if(col.a>.5)met*=mix(vec3(1.),al,.9);
 vec3 o=mix(ena,met,smoothstep(.3,.7,col.a));
 if(dim>.5){float l=dot(o,vec3(.3,.5,.2));o=vec3(.95,.96,1.)*l*.16+.012;}
 o=o*(1.+o*.12)/(1.+o*.62);return vec4(pow(max(o,0.),vec3(1./2.2)),1.);}
void main(){vec4 c=vec4(0.);for(int i=0;i<2;i++)for(int j=0;j<2;j++)c+=shade(v+(vec2(float(i),float(j))-.5)*px);gl_FragColor=c*.25;}`;
function engine(cv){const g=cv.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:false,preserveDrawingBuffer:true});if(!g)return null;
 const sh=(t,s)=>{const o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))throw new Error(g.getShaderInfoLog(o)||'shader');return o};
 const prog=(fs)=>{const p=g.createProgram(),u={};g.attachShader(p,sh(g.VERTEX_SHADER,VS));g.attachShader(p,sh(g.FRAGMENT_SHADER,fs));g.bindAttribLocation(p,0,'a');g.linkProgram(p);return [p,n=>u[n]??=g.getUniformLocation(p,n)]};
 const [P,U]=prog(FS),[Q,V]=prog(BS),fb=g.createFramebuffer();
 g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);
 // units 0 to 3: the finished ones, 4 to 6: what a step reads
 const at=(i,t)=>{g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,t)},mk=(f)=>{const t=g.createTexture();at(7,t);for(const [a,b] of [[g.TEXTURE_MIN_FILTER,f],[g.TEXTURE_MAG_FILTER,f],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,a,b);return t};
 const [fn,fc,bn,bc]=[0,1,2,3].map(()=>mk(g.LINEAR)),[C,H,M,K,A,B,W]=[...'CHMKABW'].map(()=>mk(g.NEAREST));let size=0;
 g.useProgram(P);['fn','fc','bn','bc'].forEach((n,i)=>g.uniform1i(U(n),i));g.useProgram(Q);['a','b','c'].forEach((n,i)=>g.uniform1i(V(n),i+4));
 // one step: into this texture. All three places are set: one still bound from the step before cannot be written to
 const step=(to,mode,from,r=[0,0,0,0],dir=[0,0])=>{for(let i=0;i<3;i++)at(4+i,from[i]||null);g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,to,0);g.uniform1f(V('mode'),mode);g.uniform4f(V('r'),...r);g.uniform2f(V('dir'),...dir);g.drawArrays(g.TRIANGLES,0,3)};
 function side(d,n,c){const z=S/512,r=[2,z>1?2:1,2*z,2*z],w=[9*z,9*z,0,0];
  [[C,0],[H,1],[M,2],[K,3]].forEach(([t,i])=>{at(7,t);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,d.raw[i].canvas)});at(7,null);
  step(B,0,[H,K],w,[1,0]);step(W,1,[B],w,[0,1]);step(B,0,[H,K],r,[1,0]);step(A,1,[B],r,[0,1]);
  step(n,2,[A]);g.colorMask(true,true,true,false);step(c,3,[A,C,W]);g.colorMask(false,false,false,true);step(c,5,[M]);g.colorMask(true,true,true,true)}
 return {load(m,s=512,seen=true){S=s;g.useProgram(Q);g.bindFramebuffer(g.FRAMEBUFFER,fb);g.viewport(0,0,S,S);g.uniform1f(V('s'),S);g.uniform1f(V('z'),S/512);g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL,g.NONE);
  if(size!==S){size=S;[fn,fc,bn,bc,A,B,W].forEach(t=>{at(7,t);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,S,S,0,g.RGBA,g.UNSIGNED_BYTE,null)});at(7,null)}
  side(m.front(),fn,fc);if(seen)side(m.back(),bn,bc);else step(bn,4,[fn]);      // a back that nobody sees: only its outline counts, for how thick the medal is
  g.bindFramebuffer(g.FRAMEBUFFER,null);[fn,fc,bn,bc].forEach((t,i)=>at(i,t));for(const i of [4,5,6])at(i,null);
  g.useProgram(P);g.uniform3fv(U('tint'),METAL[m.metal]);g.uniform1f(U('dim'),m.got?0:1)},
 draw(ry,rx,sweep=0){const cy=Math.cos(-ry),sy=Math.sin(-ry),cx=Math.cos(-rx),sx=Math.sin(-rx);g.viewport(0,0,cv.width,cv.height);g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT);
  g.uniformMatrix3fv(U('R'),false,[cy,0,-sy,sy*sx,cx,cy*sx,sy*cx,-sx,cy*cx]);g.uniform1f(U('px'),1/cv.width);g.uniform1f(U('sweep'),sweep);g.drawArrays(g.TRIANGLES,0,3)}}}
// ---- parts of the pictures
const P=svg,HI={h:.85},cut={h:.12,m:0,c:'#0b0b0c'};
const dots=(d,a,r,o)=>a.forEach(([x,y,s])=>d.fill(circ(x,y,s||r),o));
const star=(x,y,r,q=.45,n=5)=>{const p=new Path2D();for(let i=0;i<n*2;i++){const t=i*Math.PI/n-Math.PI/2,k=i%2?r*q:r;p[i?'lineTo':'moveTo'](x+k*Math.cos(t),y+k*Math.sin(t))}p.closePath();return p};
const front=(shape,stops,art,rim)=>Object.assign(()=>{const d=sheet();d.body(shape,stops,rim);d.clip(shape,()=>art(d));d.end();return d},{cols:stops});
const arc=(r,a,b,x=0,y=0)=>{const p=new Path2D();p.arc(x,y,r,a,b);return p};
const mix=(...a)=>{const p=new Path2D();a.forEach(x=>Array.isArray(x)?p.addPath(x[0],x[1]):p.addPath(x));return p};
const at=(x,y,deg=0,s=1)=>new DOMMatrix().translate(x,y).rotate(deg).scale(s);
const rays=(d,n,x=0,y=0,a=.15,h=.42)=>{for(let i=0;i<n;i++){const t=i*TAU/n,w=TAU/n/4;d.fill(P(`M${x} ${y}L${x+2.4*Math.cos(t-w)} ${y+2.4*Math.sin(t-w)}L${x+2.4*Math.cos(t+w)} ${y+2.4*Math.sin(t+w)}Z`),{c:`rgba(255,255,255,${a})`,h,m:0})}};
const rings=(d,x,y,r0,n,s,a=.14)=>{for(let i=n;i--;)d.line(circ(x,y,r0+i*s),s*.42,{c:`rgba(255,255,255,${a})`,h:.42,m:0})};
const clo=(d,p,c,w=.045,h=.6)=>{d.fill(p,{c,m:0,h});d.line(p,w,{h:.88})};
const leaf=(x,y,l,w,deg)=>mix([(()=>{const p=new Path2D();p.ellipse(l/2,0,l/2,w,0,0,TAU);return p})(),at(x,y,deg)]);
const gear=(n,r,k)=>{const p=new Path2D();for(let i=0;i<n;i++){const a=i*TAU/n,w=TAU/n;[[-.27,r-k],[-.17,r],[.17,r],[.27,r-k]].forEach(([f,q],j)=>p[i||j?'lineTo':'moveTo'](q*Math.sin(a+f*w),-q*Math.cos(a+f*w)))}p.closePath();return p};
const heart=svg('M0 .9C-.3.66-.94.26-.94-.28-.94-.62-.7-.84-.45-.84-.22-.84-.06-.72 0-.56 .06-.72.22-.84.45-.84.7-.84.94-.62.94-.28 .94.26.3.66 0 .9Z');
const pumpkin=svg('M-.1-.66C-.12-.8-.2-.88-.28-.92L-.08-.96C.04-.9.1-.8.1-.68 .3-.78.52-.72.64-.58.86-.5.96-.2.94.12.92.5.74.78.46.84.3.94.12.94 0 .88-.12.94-.3.94-.46.84-.74.78-.92.5-.94.12-.96-.2-.86-.5-.64-.58-.52-.72-.3-.76-.1-.66Z');
const egg=svg('M0-.95C.4-.95.74-.2.74.25A.74.68 0 0 1-.74.25C-.74-.2-.4-.95 0-.95Z');
const cube=svg('M0-.96L.84-.48V.48L0 .96-.84.48V-.48Z');
const bowl=svg('M-.88.16H.88C.86.56.6.86.34.94H-.34C-.6.86-.86.56-.88.16Z'),nozzle=svg('M-.27-.97H.27V-.74H.17L.07-.55H-.07L-.17-.74H-.27Z'),heap=svg('M-.76.3C-.84-.04-.6-.26-.42-.34-.28-.5-.12-.52 0-.6 .12-.52.28-.5.42-.34.6-.26.84-.04.76.3Z');
const spool=(d,x,y,c1,c2)=>{d.fill(circ(x,y,.53),{h:.8});for(let i=0;i<5;i++)d.line(circ(x,y,.44-i*.05),.05,{c:i%2?c2:c1,m:0,h:.55+(i%2)*.1});d.fill(circ(x,y,.21),{h:.92});d.fill(circ(x,y,.1),{...cut});for(let i=0;i<3;i++){const a=i*TAU/3-Math.PI/2;d.fill(circ(x+.155*Math.cos(a),y+.155*Math.sin(a),.022),{...cut})}};
const watch=mix(circ(0,.14,.79),rr(-.15,-.97,.3,.3,.07),[rr(-.11,-.12,.22,.3,.05),at(.57,-.5,41)],[rr(-.11,-.12,.22,.3,.05),at(-.57,-.5,-41)]);
const slot=mix(svg('M-.7.93Q-.8.93-.8.83V-.3C-.8-.72-.45-.94-.06-.94S.68-.72.68-.3V.83Q.68.93.58.93Z'),rr(.6,.1,.3,.14,.05),rr(.78,-.36,.1,.58,.05),circ(.83,-.42,.14));
const crust=wave(18,.89,.045);
const cat=svg('M-.8-.9C-.72-.96-.62-.9-.3-.62-.1-.67.1-.67.3-.62.62-.9.72-.96.8-.9.9-.8.86-.3.84-.06.9.1.88.3.8.44.62.78.3.93 0 .93S-.62.78-.8.44C-.88.3-.9.1-.84-.06-.86-.3-.9-.8-.8-.9Z');
const stem=(()=>{const h=.055,q=mix(svg('M-.46.0C-.4-.4-.2-.7.12-.86L.2-.78C-.06-.6-.24-.36-.33.02Z'),svg('M.38.14C.38-.24.28-.56.1-.8L.2-.88C.42-.62.5-.28.51.14Z'),svg('M.12-.82C.3-1 .66-1 .92-.76 .7-.56.34-.56.12-.82Z'));return q})();
const nz=svg('M-.62-.46H.38C.46-.46.5-.4.5-.34V.2C.5.26.47.3.42.33L.1.62V.82H-.34V.62L-.66.33C-.71.3-.74.26-.74.2V-.34C-.74-.4-.7-.46-.62-.46Z'),cap=svg('M-.78-.4C-.84-.78-.54-.97-.12-.97S.42-.82.47-.6C.62-.57.72-.5.74-.4Z'),cane=mix(svg('M.5.06V-.02A.19.19 0 0 1 .88-.02H.76A.07.07 0 0 0 .62-.02V.06Z'),rr(.76,-.03,.12,.97,.05)),drip=svg('M-.21.8H-.03C-.03.9-.05.97-.12.97S-.21.9-.21.8Z');
const T=(p,m)=>mix([p,m]),W={c:'#fff',m:0,h:.6},tip=svg('M-.27-.28H.27C.32-.28.34-.25.34-.21V.08L.12.32V.46H-.12V.32L-.34.08V-.21C-.34-.25-.32-.28-.27-.28Z');
const eye=(d,x,y,r,k=0)=>{d.fill(circ(x,y,r),{...cut});d.fill(circ(x+r*.35,y-r*.35,r*.32),{c:'#fff',m:0,h:.7})};
const stage=mix(rr(-.9,-.93,1.8,.42,.12),rr(-.8,-.7,1.6,1.62,.1));
const boost=svg('M-.14.34V-.14C-.14-.34-.06-.44 0-.5 .06-.44.14-.34.14-.14V.34Z'),flam=svg('M-.12.32H.12C.16.56.05.7 0 .88-.05.7-.16.56-.12.32Z');
const alarm=mix(circ(0,.08,.64),circ(-.36,-.55,.24),circ(.36,-.55,.24),rr(-.05,-.86,.1,.36,.03),rr(-.17,-.95,.34,.13,.06),rr(-.8,-.02,1.6,.2,.05),[boost,at(-.79,.02)],[boost,at(.79,.02)],[flam,at(-.79,.02)],[flam,at(.79,.02)]);
const nightcap=svg('M-.62-.3C-.64-.72-.3-.95.08-.93 .52-.9.84-.58.88-.16L.7-.12C.66-.32.62-.4.55-.46L.6-.3Z');
const sleeper=mix(circ(0,.17,.75),nightcap,rr(-.7,-.45,1.38,.22,.11),circ(.79,-.06,.16),circ(.66,-.2,.14),circ(.59,-.33,.11));
const sting=svg('M-.17.7H.17V.8L.07.9V.96H-.07V.9L-.17.8Z');
const bee=mix(circ(0,.24,.54),circ(0,-.42,.34),leaf(.22,.04,.74,.25,-24),leaf(-.22,.04,.74,.25,204),sting,leaf(.1,-.66,.28,.04,-62),leaf(-.1,-.66,.28,.04,242),circ(.23,-.88,.07),circ(-.23,-.88,.07));
const hamsterShape=mix(circ(0,-.16,.6),circ(-.42,-.7,.22),circ(.42,-.7,.22),circ(-.5,.26,.44),circ(.5,.26,.44),circ(0,.42,.46),circ(0,.74,.2));
const mini=(d,x,y,a,b)=>{d.fill(circ(x,y,.27),{h:.94});for(let i=0;i<3;i++)d.line(circ(x,y,.215-i*.045),.046,{c:i%2?b:a,m:0,h:.68+(i%2)*.08});d.fill(circ(x,y,.095),{h:.97});d.fill(circ(x,y,.045),{...cut})};
const towel=svg('M-.68-.8H.68V.68C.5.74.34.62.17.68S-.17.74-.34.68-.55.64-.68.68Z'),fringe=mix(...[...Array(9)].map((_,i)=>rr(-.655+i*.1535,.6,.082,.33,.03)));
const towelShape=mix(towel,fringe,rr(-.9,-.92,1.8,.17,.08),circ(-.86,-.835,.1),circ(.86,-.835,.1));
const burst=star(0,0,.97,.79,14);
const snail=svg('M-.93.62C-.8.44-.62.4-.4.4H.28C.36.2.34-.04.42-.22 .52-.4.84-.38.88-.12 .92.2.8.62.5.66H-.86C-.92.66-.95.65-.93.62Z');
const snailShape=mix(snail,circ(-.2,-.06,.57),leaf(.56,-.24,.4,.05,-104),leaf(.74,-.24,.38,.05,-68),circ(.46,-.68,.16),circ(.86,-.62,.13),rr(-.92,.58,1.84,.32,.05));
// ---- the medals: metal, where the writing goes on the back [x, y, width], the front. w: what differs (language, color, time)
const ART={
eiffel:{metal:'copper',f:w=>front(arch,['#ff9f5a','#f0486a','#4a1f86'],d=>{rays(d,22,0,-.2,.2);d.grad(circ(0,-.2,.42),['#fff0b0','#ffb545'],{h:.45},[0,-.6,0,.2]);d.fill(P('M-.03-.84H.03L.07-.3 .15.12C.22.42.36.62.54.78H.28C.2.6.1.5 0 .5S-.2.6-.28.78H-.54C-.36.62-.22.42-.15.12L-.07-.3Z'),{h:.95});d.fill(rr(-.18,-.02,.36,.07,.02),{h:1});d.fill(rr(-.31,.33,.62,.08,.02),{h:1});d.fill(P('M-.05.0L0-.22 .05.0ZM-.1.3L0 .09 .1.3Z'),{c:'#d23f52',m:0,h:.3});for(const s of [-1,1])d.fill(circ(s*.5,.72,.16),{c:'#1f7a4d',m:0,h:.6})})},
km:{metal:'gold',f:w=>front(circ(),['#ff4f93','#d81e63'],d=>{for(let i=0;i<7;i++)d.line(circ(0,0,.8-i*.048),.03,{h:.62-i%2*.0,c:i%2?'#ff86b4':'#ff6aa3',m:0});d.fill(circ(0,0,.475),{h:.95});d.fill(circ(0,0,.41),{c:'#7d0f3a',m:0,h:.3});d.text('1',0,.16,.62);d.text('km',0,.33,.17,{w:700})})},
zug:{metal:'gold',f:w=>front(poly(6),['#8fd6ff','#2f86e6','#123a86'],d=>{rays(d,24,-.4,-.5,.2);d.fill(circ(-.45,-.42,.15),{c:'#ffe28a',m:0,h:.6});clo(d,P('M-1.1.7L-.42-.12-.16.18.12-.52 1.1.7V1.1H-1.1Z'),'#1c4a92',.03,.6);d.fill(P('M-.42-.12L-.22.12-.3.2-.42.08-.53.2-.62.12ZM.12-.52L.42-.08.28.04.15-.08.0.06-.11-.08Z'),{h:.8,m:0,c:'#fff'});d.line(P('M.12-.5V-.8M.02-.7H.22'),.04,{h:.95});d.text(w.height,0,.6,.22,{h:.92})})},
everest:{metal:'silver',f:w=>front(poly(3,1.16,-Math.PI/2,.24),['#ffcf6b','#ff6f91','#5b2bb0'],d=>{rays(d,26,0,.1,.2);clo(d,P('M-1.1.8L0-.56 1.1.8Z'),'#3a2486',.03,.6);d.fill(P('M0-.56L.32-.16.16.0.02-.14-.12.04-.32-.16Z'),{h:.8,m:0,c:'#fff'});d.line(P('M0-.54V-.84'),.03,{h:.95});d.fill(P('M0-.84L.18-.77 0-.7Z'),{c:'#ff2e55',m:0,h:.9});d.text(w.height,0,.4,.2,{h:.95})})},
mar:{metal:'gold',f:w=>front(wave(16,.88,.05),['#22c97a','#056b41'],d=>{rays(d,32,0,0,.13);for(const s of [-1,1]){d.line(arc(.64,s>0?-.95:Math.PI-1.3,s>0?1.3:Math.PI+.95),.03,HI);for(let i=0;i<9;i++){const a=(s>0?1.2-i*.26:Math.PI-1.2+i*.26);for(const q of [-1,1])d.fill(leaf(.64*Math.cos(a),.64*Math.sin(a),.17,.042,a*57.3-s*90+q*32),{h:.88})}}d.text(w.height,0,.1,.4,{max:.86,h:.97});d.text('km',0,.31,.19,{w:700})})},
all:{metal:'gold',f:w=>front(circ(),['#070a26','#1b2170','#5a3fe0'],d=>{rings(d,0,1.3,.75,9,.13,.09);d.grad(circ(0,1.35,.95),['#5fe0ff','#1c7fd6'],{h:.6},[0,.4,0,1]);d.line(circ(0,1.35,.95),.03,HI);d.fill(circ(.52,-.46,.15),{c:'#ffc25a',m:0,h:.65});d.line((()=>{const p=new Path2D();p.ellipse(.52,-.46,.26,.07,-.35,0,TAU);return p})(),.03,HI);[[-.55,-.4,.1],[-.3,-.72,.07],[.68,.02,.07],[-.7,.06,.06],[.34,.16,.05]].forEach(a=>d.fill(star(a[0],a[1],a[2],.3,4),{h:.9}));
 d.fill(P('M-.13.2H.13L.1.42 0 .72-.1.42Z'),{c:'#ff7a1a',m:0,h:.6});d.fill(P('M-.07.2H.07L0 .5Z'),{c:'#fff0a0',m:0,h:.7});clo(d,P('M-.18.0L-.4.3-.18.24ZM.18.0L.4.3.18.24Z'),'#ff2e63',.035,.6);d.fill(P('M-.18.2H.18L.22-.24C.2-.5.1-.68 0-.8-.1-.68-.2-.5-.22-.24Z'),{h:.97});d.fill(P('M-.155-.5C-.1-.65-.05-.73 0-.8.05-.73.1-.65.155-.5Z'),{c:'#ff2e63',m:0,h:.92});d.fill(circ(0,-.24,.1),{c:'#25c4ff',m:0,h:.6})})},
p100:{metal:'gold',f:w=>front(rr(-.86,-.86,1.72,1.72,.42),['#111','#111'],d=>{['#ff3b5c','#ff6a2e','#ffa826','#ffd93b','#8fd93b','#2ecf74','#1fc2c9','#2f8bff','#6a5bff','#b04dff'].forEach((c,i)=>{d.fill(rr(-1,-.9+i*.18,2,.17,.05),{c,m:0,h:.36+(i%2)*.05});d.line(P(`M-1 ${-.9+i*.18}H1`),.014,{h:.62})});d.text('100',0,.26,.76,{max:1.36,h:.7,c:'#1a1206',m:0});d.text('100',0,.23,.74,{max:1.32,h:.97})})},
row:{metal:'gold',f:w=>front(shield,['#38e08a','#0c9a5c','#045233'],d=>{rays(d,20,0,.05,.14);d.fill(star(0,-.62,.13),HI);d.fill(star(-.3,-.55,.085),HI);d.fill(star(.3,-.55,.085),HI);d.text('50',0,.12,.58,{max:.95,h:.95});d.line(P('M-.26.44L-.06.62.32.3'),.12,{h:.95})})},
week:{metal:'gold',f:w=>front(poly(7),['#2b2f45','#11131f'],d=>{rays(d,28,0,0,.08);['#ff4d5e','#ff8a2e','#ffc933','#36cf74','#27b7e0','#4f7dff','#b05bff'].forEach((c,i)=>{const a=-Math.PI/2+i*TAU/7;d.line(arc(.67,a-.3,a+.3),.2,{h:.85});d.line(arc(.67,a-.29,a+.29),.13,{h:.55,m:0,c})});d.text('7',0,.27,.78,{h:.97})})},
h12:{metal:'gold',f:w=>front(watch,['#ff9f43','#c2410c'],d=>{d.fill(watch,{h:.72});for(const x of [-.08,0,.08])d.line(P(`M${x}-.93V-.76`),.025,{h:.45});d.line(circ(0,.14,.73),.09,{h:.95});d.grad(circ(0,.14,.68),['#ffb347','#d9480f'],{h:.35},[0,-.5,0,.8]);d.clip(circ(0,.14,.68),()=>rays(d,24,0,.14,.12));
 for(let i=0;i<12;i++){const a=i*TAU/12;d.line(P(`M${.5*Math.cos(a)} ${.14+.5*Math.sin(a)}L${.6*Math.cos(a)} ${.14+.6*Math.sin(a)}`),i%3?.03:.065,HI)}d.line(P('M0 .14V-.3'),.075,HI);d.line(P('M0 .14L-.2.02'),.075,HI);d.fill(circ(0,.14,.08),{h:.98});d.text('12 h',0,.5,.19,{h:.88})},.0001)},
kg:{metal:'gold',f:w=>front(drop,w.tint||['#fffaf0','#e9dfc4'],d=>{rays(d,22,0,.3,w.tint?.14:.5,.41);d.line(circ(.0,.3,.47),.03,HI);d.fill(P('M-.2-.3C-.34-.1-.42.0-.46.1-.36-.02-.22-.12-.2-.3Z'),{c:'#fff',m:0,h:.6});d.text('1',0,.42,.6,{h:.97});d.text('kg',0,.62,.2,{h:.9})})},
leer:{metal:'gold',f:w=>front(circ(),['#33322e','#121211'],d=>{d.line(circ(0,0,.74),.05,HI);for(let i=0;i<6;i++){const a=i*TAU/6;d.line(P(`M${.3*Math.cos(a)} ${.3*Math.sin(a)}L${.74*Math.cos(a)} ${.74*Math.sin(a)}`),.1,HI)}d.fill(circ(0,0,.38),HI);d.fill(circ(0,0,.3),{c:'#ffb12e',m:0,h:.35});d.text('10',0,.12,.34,{h:.9})})},
heavy:{metal:'steel',f:w=>front(kettle,['#ff5a4d','#a3121d'],d=>{rays(d,22,0,.3,.13);d.fill(rr(-.22,-.74,.44,.32,.12),{...cut});d.line(rr(-.22,-.74,.44,.32,.12),.05,HI);d.line(circ(0,.3,.5),.035,HI);d.text('500',0,.36,.42,{max:.82,h:.95});d.text(w.gram,0,.56,.15,{w:700,max:.8})})},
light:{metal:'gold',f:w=>front(circ(),['#8fe9ff','#2f8fe8'],d=>{rings(d,.1,-.05,.3,9,.12,.2);const F='M.54-.7C.08-.66-.4-.32-.4.18-.4.28-.36.36-.32.42.22.38.6-.06.54-.7Z';d.fill(P(F),{h:.85,m:0,c:'#fff'});d.line(P(F),.035,HI);d.line(P('M-.56.72C-.38.32-.02-.1.38-.5'),.05,{h:.97});for(const [a,b,c,e] of [[-.22,.18,-.36,.02],[-.06,-.02,-.22,-.2],[.1,-.2,.02,-.42],[.24,-.36,.22,-.56],[-.14,.1,.12,.2],[.02,-.1,.32,-.02],[.18,-.28,.46,-.26]])d.line(P(`M${a} ${b}L${c} ${e}`),.028,{h:.93})})},
four:{metal:'gold',f:w=>front((()=>mix(...[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y])=>circ(x*.42,y*.42,.5)),rr(-.45,-.45,.9,.9,.1)))(),['#ff4d4d','#222'],d=>{d.fill(d.shape,{h:.7});[['#ff3d3d','#c4122e',-1,-1],['#ffd23a','#ff9a1f',1,-1],['#33a6ff','#1557d6',1,1],['#3fe085','#0c9a55',-1,1]].forEach(([c,e,x,y])=>{const X=x*.42,Y=y*.42;d.grad(circ(X,Y,.43),[c,e],{h:.38},[0,Y-.4,0,Y+.4]);d.clip(circ(X,Y,.43),()=>rays(d,16,X*.35,Y*.35,.18));d.line(circ(X,Y,.45),.05,{h:.92})});d.fill(rr(-.27,-.27,.54,.54,.16),{h:.97});d.text('4',0,.17,.48,{c:'#3a2a10',m:0,h:.5})},.0001)},
night:{metal:'gold',f:w=>front(circ(),['#0b1040','#33278f','#b04fc9'],d=>{rings(d,-.1,-.08,.55,8,.12,.13);d.fill((()=>{const p=new Path2D();p.arc(-.08,-.08,.55,.7,5.0);p.quadraticCurveTo(-.3,.1,.34,.27);p.closePath();return p})(),{h:.97});[[.3,-.36,.17],[.58,-.02,.1],[.2,-.02,.08],[.56,-.5,.07]].forEach(a=>d.fill(star(...a),{h:.92}));d.fill(P('M-1 .62H-.6V.5H-.36V.66H-.1V.44H.12V.6H.34V.5H.62V.62H1V1H-1Z'),{c:'#0a0c2c',m:0,h:.7});[[-.5,.6],[.0,.54],[.02,.68],[.46,.6],[-.24,.76]].forEach(([x,y])=>d.fill(rr(x-.035,y-.035,.07,.07,.01),{c:'#ffd54a',m:0,h:.8}))})},
boat:{metal:'gold',f:w=>front(circ(),['#ffd9a0','#ff8f6b','#e2557a'],d=>{for(let i=0;i<22;i++){const t=i*TAU/22,w=.07;d.fill(P(`M.4-.3L${.4+2.4*Math.cos(t-w)} ${-.3+2.4*Math.sin(t-w)}L${.4+2.4*Math.cos(t+w)} ${-.3+2.4*Math.sin(t+w)}Z`),{c:'rgba(255,255,255,.2)',h:.42,m:0})}d.fill(circ(.4,-.3,.24),{c:'#fff0a8',m:0,h:.46});d.fill(P('M-1 .38C-.75.26-.5.5-.25.38S.25.5.5.38.75.26 1 .38V1H-1Z'),{c:'#1aa7b8',m:0,h:.42});d.fill(P('M-.6.02H.72C.66.3.5.42.36.46H-.42C-.54.34-.6.18-.6.02Z'),{h:.88});d.fill(P('M-.34.0V-.42H.2L.3.0Z'),{h:.8});d.fill(rr(-.42,-.5,.7,.1,.03),{h:.93});d.fill(rr(-.2,-.76,.16,.28,.03),{h:.85});d.fill(rr(-.24,-.32,.2,.22,.03),{...cut,c:'#a83a56'});d.fill(rr(.03,-.32,.14,.22,.03),{...cut,c:'#a83a56'});d.line(P('M-1 .58C-.75.46-.5.7-.25.58S.25.7.5.58.75.46 1 .58'),.045,{h:.75,m:0,c:'#8fe9ef'});d.line(P('M-.7.76C-.45.66-.25.86 0 .76S.45.66.7.76'),.045,{h:.75,m:0,c:'#8fe9ef'})})},
double:{metal:'steel',f:w=>front(mix(circ(-.4,-.2,.53),circ(.4,.2,.53)),['#222','#222'],d=>{spool(d,-.4,-.2,'#2f9bff','#1470dd');spool(d,.4,.2,'#ff4f93','#e02370');d.clip(circ(-.4,-.2,.53),()=>d.clip(P('M-.2-.8H.4V.0H-.2Z'),()=>spool(d,-.4,-.2,'#2f9bff','#1470dd')))},.0001)},
spag:{metal:'gold',f:w=>front(mix(heap,bowl,nozzle),['#ff5a3c','#ff5a3c'],d=>{d.fill(d.shape,{h:.7});d.fill(heap,{c:'#c77a12',m:0,h:.3});
  const N=(p,h)=>{d.line(p,.125,{h:h-.08,m:0,c:'#b8690a'});d.line(p,.088,{h,m:0,c:'#ffcf3f'});d.line(p,.03,{h:h+.02,m:0,c:'#fff0a8'})};
  d.clip(heap,()=>{['M-.8.2C-.5-.2-.2.1 0-.12S.5-.3.8.2','M-.7.0C-.4-.4-.1-.2.1-.36S.6-.1.7.1','M-.75.25C-.6-.1-.3-.34 0-.1S.4.2.78.05','M-.5-.3C-.2.1.2.2.5-.3','M-.62-.1C-.3.2.3-.3.62.2','M-.35-.4C-.4-.1.1.0.35-.4','M-.8.1C-.3.3.2-.1.8.24','M-.2-.5C-.3-.2.3-.25.2-.5'].forEach((s,i)=>N(P(s),.5+i*.045))});
  d.fill(bowl,{h:.9});const in1=svg('M-.79.25H.79C.75.56.54.78.31.85H-.31C-.54.78-.75.56-.79.25Z');d.grad(in1,['#ff4a3a','#b3111f'],{h:.5},[0,.2,0,.9]);
  d.clip(in1,()=>d.line(P('M-.9.5L-.7.38-.5.5-.3.38-.1.5.1.38.3.5.5.38.7.5.9.38'),.06,{c:'#ffe9c9',m:0,h:.6}));
  ['M-.5.02C-.56.2-.62.34-.52.46S-.36.62-.46.7','M-.14.0C-.1.2-.24.3-.16.44','M.3.0C.26.2.42.3.36.5S.2.66.3.76','M.58.04C.66.18.56.28.62.4'].forEach(s=>{d.line(P(s),.15,{h:.86});N(P(s),.96)});
  d.fill(nozzle,{h:.85});for(const y of [-.9,-.82])d.line(P(`M-.27 ${y}H.27`),.02,{h:.5});d.line(P('M0-.56C-.02-.48.05-.44 0-.36'),.09,{c:'#ffcf3f',m:0,h:.95})},.0001)},
come:{metal:'gold',f:w=>front(circ(),['#5b1fd0','#2a0a73'],d=>{rays(d,18,0,.1,.12);const C=['#ff3d2e','#ff6a2a','#ff9a2a','#ffc53a','#ffe36a'];
 for(const s of [-1,1])for(let i=0;i<5;i++)clo(d,leaf(s*.08,.12,.82-i*.07,.085,s>0?-12-i*16:192+i*16),C[i],.035,.5+i*.05);
 [[-26,.5],[26,.5],[0,.62]].forEach(([a,l],i)=>clo(d,leaf(0,.2,l,.085,90+a),C[i+1],.035,.62));
 clo(d,svg('M0-.5C.16-.4.2-.12.14.16.1.3.04.36 0 .4-.04.36-.1.3-.14.16-.2-.12-.16-.4 0-.5Z'),'#ff5a2a',.04,.8);clo(d,circ(0,-.47,.13),'#ffb52e',.04,.88);d.fill(P('M.08-.52L.28-.45.08-.4Z'),{h:.95});d.fill(circ(.03,-.5,.028),{...cut});
 for(const a of [-14,0,14])d.line(P(`M0-.58L${Math.sin(a/57)*.24} ${-.58-.2*Math.cos(a/57)}`),.035,{h:.92})})},
rain:{metal:'gold',f:w=>front(circ(),['#4fb4ff','#bfe9ff'],d=>{rays(d,24,0,.34,.2);['#ff3b4e','#ff8a1f','#ffd21f','#26c767','#2482ff','#8a45ff'].forEach((c,i)=>{const r=.74-i*.1;d.line(arc(r,Math.PI,TAU,0,.34),.1,{h:.86});d.line(arc(r,Math.PI,TAU,0,.34),.078,{c,m:0,h:.62})});for(const s of [-1,1])[[.64,.42,.17],[.44,.34,.21],[.25,.43,.15]].forEach(a=>d.fill(circ(s*a[0],a[1],a[2]),{h:.92,m:0,c:'#fff'}))})},
xmas:{metal:'gold',f:w=>front(star(0,0,1.0,.62,8),['#ff3348','#8c0d22'],d=>{rays(d,16,0,0,.2);for(let i=0;i<8;i++){const a=i*TAU/8+TAU/16*0,c=Math.cos(a),e=Math.sin(a);d.line(P(`M0 0L${.7*c} ${.7*e}`),.05,HI);for(const r of [.3,.46,.6])for(const q of [-1,1]){const b=a+q*.75,l=.2-r*.16;d.line(P(`M${r*c} ${r*e}L${r*c+l*Math.cos(b)} ${r*e+l*Math.sin(b)}`),.034,HI)}d.fill(circ(.78*c,.78*e,.042),{c:'#fff',m:0,h:.95})}d.fill(star(0,0,.24,.62,8),{h:.98});d.fill(circ(0,0,.09),{c:'#fff',m:0,h:1})},.07)},
new:{metal:'gold',f:w=>front(wave(12,.87,.06),['#12143a','#6a2ba6'],d=>{rays(d,24,0,0,.1);['#ff4f93','#ffc93a','#3fd0ff'].forEach((c,k)=>{const [x,y,r]=[[-.36,-.36,.3],[.36,-.42,.24],[.05,.52,.26]][k];for(let i=0;i<12;i++){const a=i*TAU/12;d.line(P(`M${x+r*.35*Math.cos(a)} ${y+r*.35*Math.sin(a)}L${x+r*Math.cos(a)} ${y+r*Math.sin(a)}`),.035,{h:.7,m:0,c});}});d.text(w.year,0,.17,.48,{max:1.1,h:.97})})},
ghost:{metal:'steel',f:w=>front(arch,['#7a3bff','#1b0f4a'],d=>{rings(d,.34,-.52,.22,9,.13,.13);d.fill(circ(.34,-.52,.17),{h:.6,m:0,c:'#ffe27a'});const G='M-.46.66V-.1A.46.48 0 0 1 .46-.1V.66L.3.5.15.66 0 .5-.15.66-.3.5Z';d.fill(P(G),{h:.8,m:0,c:'#fff'});d.line(P(G),.035,HI);d.fill(leaf(-.17,-.22,.22,.075,90),{...cut,c:'#1b0f4a'});d.fill(leaf(.17,-.22,.22,.075,90),{...cut,c:'#1b0f4a'});d.fill(P('M-.11.12A.11.13 0 0 0 .11.12 .11.1 0 0 0-.11.12Z'),{...cut,c:'#ff4f93'})})},
kanal:{metal:'gold',f:w=>front(wave(8,.86,.07),['#ffd07a','#ff7f6b','#7a3f9e'],d=>{rays(d,20,.3,-.36,.22);for(const s of [-1,1])d.fill(P(s<0?'M.3-.36L-1-.62V-.2Z':'M.3-.36L1.1-.6V-.16Z'),{c:'rgba(255,248,190,.75)',m:0,h:.46});clo(d,P('M.17-.26H.43L.52.4H.08Z'),'#fff',.03,.75);d.fill(P('M.155-.12H.445L.46.03H.14ZM.12.18H.485L.505.33H.1Z'),{c:'#f0304a',m:0,h:.78});d.fill(rr(.14,-.3,.32,.07,.02),{h:.95});d.fill(rr(.2,-.46,.2,.17,.02),{c:'#fff3a0',m:0,h:.8});d.fill(P('M.16-.46L.3-.62.44-.46Z'),{h:.95});['#12b3c9','#0d86c2','#0a5aa8'].forEach((c,i)=>{const y=.34+i*.2,p=P(`M-1.2 ${y}C-1 ${y-.14}-.8 ${y+.14}-.6 ${y}S-.2 ${y-.14} 0 ${y} .4 ${y+.14}.6 ${y} 1 ${y-.14} 1.2 ${y}V1.2H-1.2Z`);clo(d,p,c,.035,.6+i*.08)});d.text('33 km',-.42,.1,.25,{h:.95})})},
iss:{metal:'gold',f:w=>front(poly(8),['#050719','#141d5c'],d=>{rings(d,.2,1.5,1.0,8,.12,.08);d.grad(circ(.1,1.45,.95),['#56e0c8','#1766d0'],{h:.6},[0,.5,0,1]);d.line(circ(.1,1.45,.95),.03,HI);[[-.6,-.6,.07],[.62,-.66,.09],[0,-.76,.05],[.76,.2,.06],[-.76,.24,.06]].forEach(a=>d.fill(star(a[0],a[1],a[2],.3,4),{h:.9}));d.line(P('M-.74-.04H.74'),.05,HI);for(const x of [-.62,-.38,.38,.62])for(const y of [-.36,.06]){clo(d,rr(x-.095,y-.02,.19,.3,.02),'#2f6bff',.028,.6);d.line(P(`M${x-.09} ${y+.13}H${x+.09}M${x} ${y}V${y+.26}`),.014,{h:.75})}d.fill(rr(-.12,-.34,.24,.6,.1),{h:.97});d.fill(rr(-.24,-.12,.48,.16,.07),{h:.92});d.fill(circ(0,-.2,.05),{c:'#ffc93a',m:0,h:.8});d.fill(circ(0,.14,.05),{c:'#ffc93a',m:0,h:.8})})},
belt:{metal:'steel',f:w=>front(gear(12,.96,.15),['#ffc52e','#f07a12'],d=>{d.line(circ(0,0,.7),.04,HI);d.clip(circ(0,0,.68),()=>{rays(d,24,0,0,.16);[['#ff3b5c',-.42],['#2f8bff',0],['#26c767',.42]].forEach(([c,x])=>{clo(d,rr(x-.16,-.16,.32,.32,.03),c,.03,.8);d.line(P(`M${x-.16}-.03H${x+.16}M${x-.16} .06H${x+.16}`),.014,{h:.92})})});d.fill(rr(-.66,.18,1.32,.22,.11),{h:.92});for(const x of [-.5,-.25,0,.25,.5])d.fill(circ(x,.29,.06),{...cut});d.text('10×',0,-.27,.32,{h:.95});d.line(P('M-.3.52H.3'),.05,HI)})},
chest:{metal:'gold',f:w=>front(circ(),['#1d9a8f','#06403f'],d=>{rays(d,26,0,-.1,.17);clo(d,P('M-.62-.08L-.54-.52C-.3-.68.3-.68.54-.52L.62-.08Z'),'#8a4416',.05,.5);[['#ff3b5c',-.4,-.02],['#ffc93a',.4,-.02],['#2f8bff',-.14,-.14],['#b04dff',.15,-.12],['#26c767',0,.04]].forEach(([c,x,y])=>{d.fill(circ(x,y,.2),{h:.9});d.fill(circ(x,y,.165),{c,m:0,h:.72});d.line(circ(x,y,.115),.014,{h:.85});d.fill(circ(x,y,.065),{h:.95})});clo(d,rr(-.64,.1,1.28,.56,.06),'#a8561c',.055,.75);d.fill(rr(-.46,.1,.1,.56,.0),HI);d.fill(rr(.36,.1,.1,.56,.0),HI);d.fill(rr(-.12,.16,.24,.26,.05),{h:.98});d.fill(circ(0,.26,.045),{...cut});d.fill(P('M-.025.26H.025L.035.37H-.035Z'),{...cut})})},
year:{metal:'rose',f:w=>front(wave(10,.87,.06),['#ffd0e4','#ff6fa8'],d=>{rays(d,24,0,.1,.25);clo(d,rr(-.62,.22,1.24,.42,.06),'#7a3a1c',.04,.6);clo(d,rr(-.42,-.12,.84,.36,.05),'#fff3df',.04,.7);d.fill(P('M-.62.22H.62V.36C.56.46.48.46.42.36.36.5.24.5.18.36.12.44.04.44-.02.36-.08.52-.22.52-.28.36-.34.44-.44.46-.48.36-.52.44-.6.42-.62.36Z'),{c:'#ff3d85',m:0,h:.82});d.fill(P('M-.42-.12H.42V-.02C.36.08.28.08.22-.02.16.1.04.1-.02-.02-.08.06-.18.06-.22-.02-.28.08-.4.06-.42-.02Z'),{c:'#3fc7ff',m:0,h:.86});d.fill(rr(-.05,-.46,.1,.35,.02),{h:.95});d.fill(P('M0-.78C.12-.64.11-.5 0-.49-.11-.5-.12-.64 0-.78Z'),{c:'#ffb01f',m:0,h:.85})})},
fav:{metal:'gold',f:w=>front(heart,['#ff5a86','#c20d45'],d=>{rays(d,26,0,-.05,.18);d.line(mix([heart,at(0,-.01,0,.76)]),.03,HI);d.text('5×',0,.12,.6,{max:.95,h:.97})})},
dry:{metal:'copper',f:w=>front(arch,['#ffd25a','#ff7a2a'],d=>{rays(d,22,.34,-.44,.24);d.fill(circ(.34,-.44,.2),{c:'#fff2b0',m:0,h:.6});clo(d,P('M-1 .5C-.5.3-.1.44.2.5S.8.42 1 .4V1H-1Z'),'#e0913a',.035,.55);const K=P('M-.12.62V-.36A.14.14 0 0 1 .16-.36V.62ZM.16.2H.34V-.02A.09.09 0 0 1 .52-.02V.26C.52.36.46.4.38.4H.16ZM-.12.06H-.3V-.12A.09.09 0 0 0-.48-.12V.14C-.48.24-.42.27-.34.27H-.12Z');clo(d,K,'#1fae5f',.04,.75);for(const x of [-.04,.08])d.line(P(`M${x}-.3V.56`),.018,{h:.86});d.fill(star(.02,-.52,.12,.5,6),{c:'#ff3d85',m:0,h:.95})})},
moon:{metal:'silver',f:w=>front(circ(),['#0a0f33','#26357e'],d=>{rings(d,0,-.12,.56,6,.12,.12);d.grad(circ(0,-.12,.54),['#fffbe6','#e8d9a0'],{h:.72},[0,-.6,0,.4]);d.line(circ(0,-.12,.54),.03,HI);[[-.2,-.3,.12],[.2,-.02,.15],[-.12,.12,.08],[.18,-.4,.07],[-.36,-.04,.06]].forEach(a=>d.fill(circ(...a),{c:'#cdb978',m:0,h:.55}));d.fill(P('M-1 .6C-.6.44-.2.6.1.56S.7.44 1 .56V1H-1Z'),{c:'#0a0e28',m:0,h:.8});for(const [x,y,s] of [[-.62,.62,.34],[-.4,.64,.26],[.6,.6,.36],[.38,.64,.24]])clo(d,P(`M${x} ${y-s*1.5}L${x+s*.42} ${y-s*.6}H${x+s*.24}L${x+s*.55} ${y}H${x-s*.55}L${x-s*.24} ${y-s*.6}H${x-s*.42}Z`),'#0f4a3f',.02,.88)})},
day3:{metal:'gold',f:w=>front(cube,['#222','#222'],d=>{d.grad(P('M0-.96L.84-.48 0 0-.84-.48Z'),['#ffe14a','#ffb01f'],{h:.55},[0,-1,0,0]);d.grad(P('M-.84-.48L0 0V.96L-.84.48Z'),['#ff4f93','#d11560'],{h:.42});d.grad(P('M.84-.48L0 0V.96L.84.48Z'),['#2fb4ff','#1450d8'],{h:.42});for(let i=1;i<6;i++){const y=-.48+i*.16;d.line(P(`M-.84 ${y}L0 ${y+.48}L.84 ${y}`),.012,{h:.6})}d.line(P('M-.84-.48L0 0 .84-.48M0 0V.96'),.07,HI);d.text('3',-.42,.42,.56,{h:.95});d.text('D',.42,.42,.56,{h:.95});d.fill(P('M0-.76L.42-.5 0-.24-.42-.5Z'),{h:.9});d.fill(P('M0-.67L.28-.5 0-.33-.28-.5Z'),{c:'#ff7a1a',m:0,h:.6})})},
hall:{metal:'copper',f:w=>front(pumpkin,['#ffa02e','#e0500c'],d=>{for(const [x,w] of [[-.52,.34],[.52,.34],[0,.4]])d.line((()=>{const p=new Path2D();p.ellipse(x,.1,w,.8,0,0,TAU);return p})(),.03,HI);const Y={c:'#ffe45a',m:0,h:.25};for(const p of ['M-.56-.08L-.34-.4-.14-.06Z','M.56-.08L.34-.4.14-.06Z','M0 .0L.1.16H-.1Z','M-.62.28C-.3.44.3.44.62.28.56.62.3.76 0 .76S-.56.62-.62.28Z']){d.fill(P(p),Y);d.line(P(p),.03,HI)}d.fill(P('M-.22.4H-.04V.54H-.22ZM.08.62H.26V.76H.08Z'),{c:'#f0701a',m:0,h:.5})})},
ost:{metal:'gold',f:w=>front(egg,['#ff8fc0','#ff8fc0'],d=>{['#ff6fae','#ffd23a','#4fd1a5','#4fa8ff','#b07bff'].forEach((c,i)=>{d.fill(P(`M-1 ${-1+i*.4}H1V${-.56+i*.4}H-1Z`),{c,m:0,h:.42+(i%2)*.06})});for(let i=0;i<4;i++){const y=-.6+i*.4;d.line(P('M-1 '+(y)+[...Array(10)].map((_,k)=>`L${-.9+k*.2} ${y+(k%2?.07:-.07)}`).join('')),.045,HI)}for(const x of [-.4,-.13,.13,.4])d.fill(circ(x,.4,.06),{c:'#fff',m:0,h:.8});for(const x of [-.36,0,.36])d.fill(star(x,.0,.1),{h:.92})})},
schnaps:{metal:'gold',f:w=>front(slot,['#ff4a5e','#a30f2b'],d=>{
 d.fill(slot,{h:.7});const B=svg('M-.62.85Q-.72.85-.72.76V-.3C-.72-.66-.4-.86-.06-.86S.6-.66.6-.3V.76Q.6.85.5.85Z');d.grad(B,['#ff5266','#a30f2b'],{h:.38});d.clip(B,()=>rays(d,24,-.06,-.1,.16));
 d.fill(circ(.83,-.42,.115),{c:'#ffc93a',m:0,h:.9});for(let i=0;i<7;i++){const a=Math.PI*(1.12+i*.127);d.fill(circ(-.06+.53*Math.cos(a),-.3+.45*Math.sin(a),.045),{c:'#ffe27a',m:0,h:.85})}
 d.fill(star(-.06,-.46,.17),{h:.97});d.fill(rr(-.66,-.24,1.2,.62,.1),{h:.92});
 for(const x of [-.43,-.06,.31]){d.fill(rr(x-.165,-.17,.33,.48,.05),{c:'#fffaf0',m:0,h:.42});d.text('2',x,.21,.44,{c:'#e0203f',m:0,h:.72})}
 d.fill(rr(-.46,.5,.8,.24,.1),{h:.9});d.fill(rr(-.39,.555,.66,.13,.05),{...cut});for(const [x,y] of [[-.24,.63],[-.06,.62],[.12,.63]]){d.fill(circ(x,y,.075),{h:.97});d.line(circ(x,y,.045),.014,{h:.7})}},.0001)},
pi:{metal:'gold',f:w=>front(crust,['#f3b35a','#c9762a'],d=>{
 for(let i=0;i<18;i++){const a=(i+.5)*TAU/18;d.line(P(`M${.74*Math.cos(a)} ${.74*Math.sin(a)}L${.86*Math.cos(a)} ${.86*Math.sin(a)}`),.03,{c:'#a85a1c',m:0,h:.3})}
 d.fill(circ(0,0,.72),{h:.9});d.grad(circ(0,0,.675),['#d6246e','#6d0f52'],{h:.32},[0,-.7,0,.7]);
 d.clip(circ(0,0,.675),()=>{[[-.5,-.2],[-.3,-.47],[.02,-.56],[.34,-.45],[.52,-.17],[.54,.18],[.32,.46],[0,.56],[-.34,.45],[-.54,.14],[-.2,.1],[.2,.12],[0,-.2]].forEach(([x,y])=>{d.fill(circ(x,y,.125),{c:'#8f1560',m:0,h:.46});d.fill(circ(x-.035,y-.04,.035),{c:'#ff9cc8',m:0,h:.5})});
  for(const k of [-.45,.45])for(const q of [0,1]){const p=q?P(`M${k-.8} .8L${k+.8}-.8`):P(`M${k-.8}-.8L${k+.8} .8`);d.line(p,.15,{c:'#b9651f',m:0,h:.55});d.line(p,.105,{c:'#ffc873',m:0,h:.66+q*.05})}});
 const Z='M-.42-.2C-.36-.34-.26-.36-.14-.36H.42M-.14-.34C-.14-.05-.18.2-.3.36M.17-.34C.13-.05.12.12.15.24.19.38.32.4.41.27';d.line(P(Z),.23,{c:'#4d0a3a',m:0,h:.6});d.line(P(Z),.145,{h:1})})},
fri13:{metal:'gold',f:w=>front(cat,['#3a2a66','#120b26'],d=>{rays(d,22,0,.1,.1);
 for(const s of [-1,1]){clo(d,P(`M${s*.7}-.76C${s*.74}-.6 ${s*.74}-.45 ${s*.7}-.3L${s*.4}-.5Z`),'#ff5fa0',.03,.5);
  const E=P(`M${s*.12}.0C${s*.2}-.24 ${s*.5}-.28 ${s*.62}-.12 ${s*.56}.12 ${s*.26}.16 ${s*.12}.0Z`);clo(d,E,'#ffe03a',.035,.7);d.fill(leaf(s*.375,-.19,.28,.05,90),{...cut});d.fill(circ(s*.375+.05,-.11,.03),{c:'#fff',m:0,h:.8});
  for(const [a,b] of [[.2,.14],[.26,.27],[.32,.4]])d.line(P(`M${s*.34} ${a}L${s*.76} ${b-.04}`),.022,{h:.88})}
 d.text('13',0,-.3,.33,{h:.98});d.fill(P('M-.09.12H.09L0 .22Z'),{c:'#ff5fa0',m:0,h:.9});d.line(P('M0 .22V.28C-.03.38-.15.38-.18.3M0 .28C.03.38.15.38.18.3'),.028,{h:.9});
 d.line(P('M-.4.6C-.2.7.2.7.4.6'),.1,{c:'#f0304a',m:0,h:.8});d.fill(circ(0,.72,.115),{h:.98});d.line(P('M-.06.73H.06'),.025,{...cut})})},
twin:{metal:'gold',f:w=>front(mix(stem,circ(-.42,.38,.5),circ(.46,.44,.48)),['#222','#222'],d=>{
 const [hh,mm]=w.clock;d.fill(d.shape,{h:.8});d.grad(svg('M.2-.82C.36-.94.62-.93.83-.76 .64-.63.38-.65.2-.82Z'),['#5fe08a','#129a55'],{h:.55},[0,-1,0,-.6]);d.line(P('M.22-.81C.4-.76.6-.75.78-.77'),.022,{h:.88});
 for(const [x,y,r] of [[-.42,.38,.5],[.46,.44,.48]]){const c=circ(x,y,r-.055);d.fill(circ(x,y,r),{h:.86});d.grad(c,['#ff4660','#a8082c'],{h:.42},[0,y-r,0,y+r]);d.clip(c,()=>rays(d,20,x,y,.13));
  d.fill(circ(x,y,r*.62),{h:.9});d.fill(circ(x,y,r*.53),{c:'#fff8ea',m:0,h:.5});for(let i=0;i<12;i++){const a=i*TAU/12;d.line(P(`M${x+r*.41*Math.cos(a)} ${y+r*.41*Math.sin(a)}L${x+r*.47*Math.cos(a)} ${y+r*.47*Math.sin(a)}`),.018,{c:'#5a1020',m:0,h:.65})}
  const H=(a,l,w)=>d.line(P(`M${x} ${y}L${x+l*Math.sin(a)} ${y-l*Math.cos(a)}`),w,{c:'#3a0a16',m:0,h:.85});H(TAU*(hh+mm/60)/12,r*.27,.045);H(TAU*mm/60,r*.41,.032);d.fill(circ(x,y,.035),{h:1})}},.0001)},
opa:{metal:'gold',f:w=>front(mix(nz,cap,cane,drip),['#ffb640','#b3541a'],d=>{
 d.fill(d.shape,{h:.72});d.fill(drip,{c:'#ff3d85',m:0,h:.85});
 d.grad(svg('M-.6-.42H.36C.42-.42.45-.38.45-.33V.19C.45.24.43.27.39.3H-.63C-.67.27-.69.24-.69.19V-.33C-.69-.38-.66-.42-.6-.42Z'),['#ffcf6a','#e08a2a'],{h:.5},[0,-.4,0,.3]);
 d.fill(svg('M-.34.62H.1V.8H-.34Z'),{h:.9});d.line(P('M-.36.62H.12'),.03,{h:.5});d.line(P('M-.27.65V.78M.03.65V.78'),.02,{h:.6});
 for(let i=0;i<6;i++)d.line(P(`M.77 ${.12+i*.13}L.87 ${.07+i*.13}`),.02,{h:.5});
 const B=svg('M-.7.1C-.6.22-.4.2-.12.18S.36.22.46.1C.48.28.34.38.2.4 .12.48-.02.52-.12.56-.22.52-.36.48-.44.4-.58.38-.72.28-.7.1Z');clo(d,B,'#fff',.028,.72);for(const [x,y] of [[-.42,.27],[-.27,.33],[-.12,.4],[.03,.33],[.18,.27]])d.line(P(`M${x} ${y-.02}C${x-.03} ${y+.03} ${x+.03} ${y+.06} ${x} ${y+.1}`),.022,{c:'#b9c0cc',m:0,h:.6});
 d.fill(P('M-.22.34C-.18.26-.06.26-.02.34-.06.31-.18.31-.22.34Z'),{...cut,c:'#5a1020'});
 for(const s of [-1,1]){const X=-.12+s*.25;d.fill(circ(X,-.09,.2),{h:.95});d.fill(circ(X,-.09,.155),{c:'#fff',m:0,h:.55});d.fill(circ(X-s*.03,-.05,.07),{...cut});d.fill(circ(X-s*.03+.025,-.075,.02),{c:'#fff',m:0,h:.6});
  d.clip(circ(X,-.09,.155),()=>{d.fill(P(`M${X-.2}-.3H${X+.2}V${s>0?-.13:-.07}L${X-.2} ${s>0?-.07:-.13}Z`),{c:'#f0a845',m:0,h:.68})});
  d.line(P(`M${-.12+s*.46}-.33L${-.12+s*.1}-.22`),.11,{c:'#fff',m:0,h:.98});d.fill(leaf(-.12+s*.02,.21,.36,.085,s>0?-6:186),{c:'#fff',m:0,h:.95})}
 d.line(P('M-.18-.1H-.06'),.035,{h:.95});d.fill(circ(-.12,.09,.095),{c:'#ff5a5a',m:0,h:.98});
 d.grad(svg('M-.72-.45C-.76-.76-.5-.91-.12-.91S.37-.78.42-.56L.44-.45Z'),['#3f8f7a','#1d5548'],{h:.62},[0,-.9,0,-.45]);d.clip(svg('M-.72-.45C-.76-.76-.5-.91-.12-.91S.37-.78.42-.56L.44-.45Z'),()=>{for(let i=-4;i<5;i++){d.line(P(`M${i*.17-.12}-1V-.4`),.022,{c:'#ffd27a',m:0,h:.66})}for(const y of [-.8,-.62])d.line(P(`M-1 ${y}H.6`),.022,{c:'#ff8a5a',m:0,h:.66})});
 d.fill(circ(-.12,-.92,.05),{h:.95});d.line(P('M-.74-.43H.68'),.07,{h:.95});d.fill(circ(.69,-.14,.125),{h:.95});d.fill(circ(.69,-.14,.09),{c:'#ffcf6a',m:0,h:.8})},.0001)},
drama:{metal:'gold',b:[0,.1,1.2],f:w=>front(stage,['#222','#222'],d=>{
 d.fill(stage,{h:.74});const I=rr(-.73,-.62,1.46,1.47,.05);d.grad(I,['#4a2590','#1b0d3d'],{h:.3},[0,-.6,0,.6]);d.clip(I,()=>{d.fill(P('M-.08-.7H.08L.62.7H-.62Z'),{c:'rgba(255,236,170,.34)',m:0,h:.36});d.fill(P('M-.8.56H.8V1H-.8Z'),{c:'#b5652a',m:0,h:.45});for(const y of [.66,.76])d.line(P(`M-.8 ${y}H.8`),.014,{c:'#7a3f16',m:0,h:.36});
  for(const s of [-1,1]){clo(d,P(`M${s*.8}-.7H${s*.34}C${s*.42}-.2 ${s*.68}-.05 ${s*.56}.88H${s*.8}Z`),'#e8263f',.03,.6);for(const q of [.52,.64])d.line(P(`M${s*(q-.02)}-.7C${s*(q+.02)}-.2 ${s*(q+.12)}.1 ${s*(q+.06)}.88`),.02,{c:'#8d0f25',m:0,h:.5})}});
 const m=at(-.02,.26,48,1.12);d.line(T(P('M0 .44C.02.56-.1.6-.06.72'),m),.06,{c:'#ff4f93',m:0,h:.7});clo(d,T(tip,m),'#ffc23d',.04,.78);d.line(T(P('M-.32.09H.32M-.11.33H.11'),m),.03,{h:.95});
 for(const s of [-1,1]){d.line(T(P(`M${s*.13-.075}-.07Q${s*.13} .01 ${s*.13+.075}-.07`),m),.034,{...cut});d.line(T(P(`M${s*.07}-.17L${s*.2}-.13`),m),.03,{...cut});d.fill(T(drop,at(-.02+s*.2-.02,.3-s*.02,0,.0)),W)}
 d.fill(T(circ(0,.06,.055),m),{...cut,c:'#a1122e'});
 d.line(T(P('M-.33.0C-.56-.12-.5-.36-.2-.27'),m),.1,{h:.95});d.line(T(P('M-.33.0C-.56-.12-.5-.36-.2-.27'),m),.055,{c:'#ffc23d',m:0,h:.88});d.fill(T(circ(-.14,-.24,.095),m),{h:.98});d.fill(T(circ(-.14,-.24,.068),m),{c:'#fff',m:0,h:.92});
 for(const [x,y,a,s] of [[-.36,-.06,-40,.075],[-.44,.12,-60,.06],[.02,-.28,20,.065]])d.fill(T(drop,at(x,y,a,s)),{c:'#53c8ff',m:0,h:.8});
 const c=at(.4,-.2,38,.95);clo(d,T(P('M-.2.12V-.12L-.1-.02 0-.2.1-.02.2-.12V.12Z'),c),'#ffd84a',.035,.85);for(const [x,q] of [[-.11,'#ff3d6e'],[0,'#3fc7ff'],[.11,'#ff3d6e']])d.fill(T(circ(x,.06,.03),c),{c:q,m:0,h:.98});
 clo(d,P('M-.84-.87H.84V-.58C.74-.48.62-.48.56-.57 .48-.47.34-.47.28-.57 .2-.47.06-.47 0-.57-.06-.47-.2-.47-.28-.57-.34-.47-.48-.47-.56-.57-.62-.48-.74-.48-.84-.58Z'),'#e8263f',.045,.8);d.text(w.pct,0,-.625,.22,{h:.99})},.0001)},
punkt:{metal:'silver',f:w=>front(circ(0,0,.93),['#222','#222'],d=>{
 d.fill(circ(0,0,.93),{h:.82});d.fill(circ(0,0,.84),{c:'#1b2547',m:0,h:.28});for(const a of [-90,-30,30,150,210]){const c=Math.cos(a/57.3),s=Math.sin(a/57.3);d.line(P(`M${.5*c} ${.5*s}L${.88*c} ${.88*s}`),.075,{h:.72})}
 d.line(circ(0,0,.625),.055,{c:'#ff3d85',m:0,h:.6});d.line(P('M-.44.44C-.5.6-.66.62-.7.48'),.05,{c:'#ff3d85',m:0,h:.62});d.text(w.left,0,.81,.17,{h:.85});
 d.fill(circ(0,0,.57),{h:.92});d.grad(circ(0,0,.515),['#ffe05a','#ff9f2a'],{h:.55},[0,-.5,0,.5]);
 for(const s of [-1,1]){d.line(P(`M${s*.2-.1} .06Q${s*.2}-.06 ${s*.2+.1} .06`),.045,{...cut});d.fill(circ(s*.33,.17,.07),{c:'#ff7a5a',m:0,h:.6})}
 d.fill(circ(0,.24,.075),{...cut,c:'#8c2410'});d.fill(circ(-.17,.36,.06),W);d.fill(circ(-.26,.42,.08),W);d.fill(circ(-.36,.36,.05),W);
 const A=P('M.9.3C.84-.16.56-.32.2-.25');d.line(A,.2,{h:.95});d.line(A,.135,{c:'#2f8bff',m:0,h:.86});clo(d,mix(circ(.1,-.24,.15),leaf(.1,-.3,.32,.055,188),leaf(.1,-.22,.33,.055,180),leaf(.1,-.14,.3,.055,172)),'#fff',.028,.94);
 for(const [x,y,a,s] of [[-.33,-.38,-30,.1],[-.16,-.45,-8,.075],[-.47,-.16,-55,.08],[.16,-.47,16,.06]])d.fill(T(drop,at(x,y,a,s)),{c:'#38b6ff',m:0,h:.9})},.0001)},
zeit:{metal:'gold',b:[0,.12,1],f:w=>front(alarm,['#222','#222'],d=>{
 d.fill(alarm,{h:.76});for(const s of [-1,1]){const m=at(s*.79,.02);d.fill(T(flam,m),{c:'#ff5a1f',m:0,h:.5});d.fill(T(flam,at(s*.79,.12,0,.62)),{c:'#ffd83a',m:0,h:.66});clo(d,T(boost,m),'#f4f6ff',.04,.72);d.fill(T(P('M-.12-.18C-.1-.33-.05-.4 0-.46 .05-.4.1-.33.12-.18Z'),m),{c:'#ff3158',m:0,h:.85});d.fill(circ(s*.79,.04,.06),{h:.95});d.fill(circ(s*.79,.04,.038),{c:'#35c4ff',m:0,h:.8});d.line(P(`M${s*.79-.12} .24H${s*.79+.12}`),.05,{c:'#ff3158',m:0,h:.85});
  d.grad(circ(s*.36,-.55,.19),['#ff6a7e','#c4122e'],{h:.6},[0,-.75,0,-.35]);d.fill(leaf(s*.36-.12,-.62,.13,.03,-50),{c:'#ffc2cb',m:0,h:.7})}
 d.fill(circ(0,.08,.64),{h:.86});d.line(circ(0,.08,.56),.07,{c:'#ff3f5c',m:0,h:.7});d.fill(circ(0,.08,.5),{h:.92});d.fill(circ(0,.08,.455),{c:'#fffaf0',m:0,h:.45});
 const q=a=>[Math.cos(a/57.3),Math.sin(a/57.3)];d.fill(P('M0 .08L.37-.134A.43.43 0 0 1 .43.08Z'),{c:'#ff9ac0',m:0,h:.48});
 for(let i=0;i<12;i++){const [c,s]=q(i*30);d.line(P(`M${.37*c} ${.08+.37*s}L${.42*c} ${.08+.42*s}`),i%3?.026:.05,{c:'#2b2550',m:0,h:.6})}
 d.text('2',.225,-.02,.17,{c:'#e0205a',m:0,h:.62});d.text('3',.27,.16,.17,{c:'#e0205a',m:0,h:.62});
 d.line(P('M0 .08V-.26'),.045,{c:'#2b2550',m:0,h:.8});d.line(P('M0 .08L-.2.2'),.06,{c:'#2b2550',m:0,h:.8});d.fill(circ(0,.08,.055),{h:.98});
 d.line(arc(.25,Math.PI*.42,Math.PI*.95,0,.08),.035,{c:'#7a5cff',m:0,h:.65});d.fill(P('M-.34.16L-.16.14-.25.0Z'),{c:'#7a5cff',m:0,h:.65})},.0001)},
dorn:{metal:'rose',b:[0,.1,1.15],f:w=>front(sleeper,['#222','#222'],d=>{
 d.fill(sleeper,{h:.8});d.fill(circ(0,.17,.68),{c:'#7a3fd6',m:0,h:.35});for(let i=0;i<5;i++)d.line(circ(0,.17,.655-i*.045),.034,{c:i%2?'#a66bff':'#c79bff',m:0,h:.5+i%2*.06});
 d.fill(circ(0,.17,.47),{h:.92});d.grad(circ(0,.17,.425),['#ffd9e6','#ff9cc0'],{h:.55},[0,-.2,0,.6]);
 for(const s of [-1,1]){const X=s*.19;d.line(P(`M${X-.1} .1Q${X} .21 ${X+.1} .1`),.036,{...cut,c:'#3a1450'});for(const k of [-.07,0,.07])d.line(P(`M${X+k} ${.15-Math.abs(k)*.4}L${X+k*1.5} ${.215-Math.abs(k)*.4}`),.022,{...cut,c:'#3a1450'});d.fill(circ(s*.3,.27,.065),{c:'#ff5f95',m:0,h:.6})}
 d.fill(circ(0,.33,.05),{...cut,c:'#8a1f4e'});d.fill(circ(.15,.4,.125),{h:.9});d.fill(circ(.15,.4,.102),{c:'#9be4ff',m:0,h:.85});d.fill(circ(.11,.36,.03),W);
 const X=-.5,Y=.7,web={c:'#f3f5ff',m:0,h:.88},R=[-98,-72,-46,-20,4];for(const a of R)d.line(P(`M${X} ${Y}L${X+.5*Math.cos(a/57.3)} ${Y+.5*Math.sin(a/57.3)}`),.016,web);for(const r of [.16,.28,.4])d.line(P(R.map((a,i)=>`${i?'L':'M'}${X+r*Math.cos(a/57.3)} ${Y+r*Math.sin(a/57.3)}`).join('')),.014,web);
 d.fill(circ(-.26,.52,.045),{...cut,c:'#2a1040'});for(const [a,b] of [[-.07,-.05],[-.08,.0],[-.07,.05],[.07,-.05],[.08,.0],[.07,.05]])d.line(P(`M-.26 .52l${a} ${b}`),.013,{...cut,c:'#2a1040'});
 clo(d,nightcap,'#3d6bea',.04,.72);d.clip(nightcap,()=>{for(const [x,y,r] of [[-.36,-.56,.075],[-.06,-.74,.07],[.14,-.52,.06],[.42,-.68,.065],[.68,-.4,.05]])d.fill(star(x,y,r),{c:'#ffe066',m:0,h:.88})});
 clo(d,rr(-.68,-.43,1.34,.18,.09),'#fff',.035,.9);clo(d,circ(.79,-.06,.135),'#fff',.03,.92);
 clo(d,circ(-.5,-.4,.12),'#ff2f5f',.025,.95);d.line(P('M-.5-.4C-.46-.44-.44-.38-.49-.36-.57-.35-.57-.46-.49-.47-.4-.46-.4-.32-.5-.31'),.016,{h:.99});d.fill(leaf(-.4,-.33,.15,.04,25),{c:'#2fae63',m:0,h:.92})},.0001)},
biene:{metal:'gold',b:[0,.24,.85],f:w=>front(bee,['#222','#222'],d=>{
 d.fill(bee,{h:.76});for(const s of [-1,1]){const m=s>0?-24:204;d.grad(leaf(s*.25,.03,.67,.2,m),['#e6f8ff','#7fd0ff'],{h:.42},[0,-.5,0,.2]);for(const k of [-9,0,9]){const a=(m+k)/57.3;d.line(P(`M${s*.3} .0L${s*.25+.56*Math.cos(a)} ${.03+.56*Math.sin(a)}`),.014,{h:.62})}}
 for(const y of [.77,.83])d.line(P(`M-.15 ${y}H.15`),.02,{h:.5});
 d.fill(circ(0,.24,.54),{h:.88});['#ffce1f','#1c1611','#ffce1f','#1c1611','#ffce1f'].forEach((c,i)=>{d.fill(circ(0,.24,.485-i*.068),{c,m:0,h:.45+(i%2?-.06:.08)})});for(let i=0;i<5;i++)d.line(circ(0,.24,.45-i*.068),.012,{c:i%2?'#3b3024':'#fff0a0',m:0,h:.6-(i%2)*.1});
 d.fill(circ(0,.24,.17),{h:.95});d.fill(circ(0,.24,.09),{...cut});for(let i=0;i<3;i++){const a=i*TAU/3-Math.PI/2;d.fill(circ(.13*Math.cos(a),.24+.13*Math.sin(a),.018),{...cut})}
 d.fill(circ(0,-.42,.34),{h:.9});d.grad(circ(0,-.42,.29),['#ffe45a','#ffb91f'],{h:.6},[0,-.7,0,-.1]);for(const s of [-1,1]){eye(d,s*.125,-.44,.075);d.fill(circ(s*.21,-.32,.045),{c:'#ff7a5a',m:0,h:.66});d.fill(circ(s*.23,-.88,.05),{c:'#ff4f93',m:0,h:.9})}
 d.line(P('M-.08-.31Q0-.21.08-.31'),.032,{...cut,c:'#4a1c08'})},.0001)},
hamster:{metal:'gold',b:[0,.14,1.2],f:w=>front(hamsterShape,['#222','#222'],d=>{
 d.fill(hamsterShape,{h:.8});for(const s of [-1,1]){d.fill(circ(s*.42,-.7,.17),{c:'#e08a35',m:0,h:.5});d.fill(circ(s*.41,-.67,.1),{c:'#ff9dbb',m:0,h:.42})}
 d.grad(mix(circ(0,-.16,.545),circ(0,.42,.4)),['#f7ab50','#e58a2e'],{h:.6},[0,-.7,0,.6]);d.clip(circ(0,-.16,.545),()=>d.fill(P('M-.1-.8H.1L.05-.3H-.05Z'),{c:'#b9601a',m:0,h:.64}));
 for(const s of [-1,1]){d.fill(circ(s*.5,.26,.44),{h:.88});d.fill(circ(s*.5,.26,.39),{c:'#fff1dc',m:0,h:.62});mini(d,s*.52,.27,s>0?'#2f9bff':'#ff3d85',s>0?'#1465d8':'#d11560')}
 for(const s of [-1,1]){eye(d,s*.24,-.24,.115);d.line(P(`M${s*.14}-.45Q${s*.26}-.52 ${s*.36}-.43`),.035,{c:'#8a4310',m:0,h:.8})}
 d.fill(mix(circ(-.09,.07,.12),circ(.09,.07,.12)),{c:'#fff',m:0,h:.86});d.fill(P('M-.08-.06H.08L0 .04Z'),{c:'#ff4f7f',m:0,h:.97});d.fill(rr(-.075,.16,.15,.16,.03),{c:'#fff',m:0,h:.95});d.line(P('M0 .17V.31M-.075.165H.075'),.016,{...cut,c:'#7a4a20'});
 clo(d,circ(0,.72,.19),'#e8203c',.04,.9);d.text('%',0,.805,.24,{h:.99})},.0001)},
h42:{metal:'gold',b:[0,0,1.15],f:w=>front(towelShape,['#222','#222'],d=>{
 d.fill(towelShape,{h:.7});for(let i=0;i<9;i++)d.fill(rr(-.64+i*.1535,.7,.05,.21,.02),{c:i%2?'#ffd83a':'#16b8c4',m:0,h:.5});
 const I=svg('M-.62-.74H.62V.61C.48.67.34.56.17.62S-.17.68-.34.62-.5.58-.62.62Z');d.grad(I,['#25d0d6','#0c87b8'],{h:.4},[0,-.7,0,.6]);d.clip(I,()=>{for(let i=0;i<14;i++)d.line(P(`M-.7 ${-.68+i*.1}H.7`),.012,{c:'rgba(255,255,255,.22)',m:0,h:.46});
  for(const [y,c,w] of [[-.55,'#ffd83a',.1],[-.43,'#ff4f93',.06],[.34,'#ff4f93',.06],[.46,'#ffd83a',.1]])d.line(P(`M-.7 ${y}H.7`),w,{c,m:0,h:.56});for(const x of [-.36,.3])d.line(P(`M${x}-.8C${x+.05}-.3 ${x-.04}.1 ${x+.02}.7`),.03,{c:'rgba(0,50,90,.2)',m:0,h:.34})});
 d.text('42',0,.24,.82,{max:1.12,h:.72,c:'#063a5c',m:0});d.text('42',0,.21,.8,{max:1.08,h:.97});
 d.line(P('M-.84-.835H.84'),.13,{h:.95});for(const x of [-.86,.86])d.fill(circ(x,-.835,.065),{c:'#ff4f93',m:0,h:.98})},.0001)},
silv:{metal:'gold',b:[0,0,1.1],f:w=>front(burst,['#26308f','#0b0d33'],d=>{rays(d,28,.05,-.02,.13);
 [[-.5,-.42,.2,'#ff4f93'],[.52,.34,.2,'#3fd0ff']].forEach(([x,y,r,c])=>{for(let i=0;i<10;i++){const a=i*TAU/10;d.line(P(`M${x+r*.4*Math.cos(a)} ${y+r*.4*Math.sin(a)}L${x+r*Math.cos(a)} ${y+r*Math.sin(a)}`),.034,{c,m:0,h:.7})}});
 for(const [x,y,a,c] of [[-.1,-.62,20,'#ffd83a'],[.14,.5,-30,'#ff4f93'],[-.62,.0,60,'#2ee08a'],[.68,-.06,10,'#ffd83a'],[.2,-.68,-40,'#2ee08a'],[.36,.62,40,'#ffd83a']])d.fill(T(rr(-.05,-.025,.1,.05,.01),at(x,y,a)),{c,m:0,h:.75});
 const m=at(-.3,.34,225,1.02);d.fill(T(rr(-.24,-.72,.48,.5,.04),m),{h:.72});for(const y of [-.66,-.56,-.46,-.36])d.line(T(P(`M-.25 ${y}L.25 ${y+.05}`),m),.05,{h:.95});clo(d,T(tip,m),'#ffb52e',.05,.8);d.fill(T(rr(-.36,-.3,.72,.4,.05),m),{h:.92});d.line(T(P('M-.12-.29V.09M.12-.29V.09'),m),.03,{h:.7});d.line(T(P('M-.12.33H.12'),m),.03,{h:.97});
 for(const [x,y,r] of [[.04,-.02,.13],[.17,-.02,.1],[.05,-.17,.1],[.2,-.17,.12],[.33,-.12,.07],[.15,-.31,.075]])d.fill(circ(x,y,r),{h:.9});for(const [x,y,r] of [[.04,-.02,.1],[.17,-.02,.075],[.05,-.17,.075],[.2,-.17,.092],[.33,-.12,.048],[.15,-.31,.05]])d.fill(circ(x,y,r),{c:'#fff',m:0,h:.86});
 for(const [a,b,c,e] of [[.3,-.24,.38,-.32],[.36,-.2,.46,-.3],[.26,-.32,.34,-.42]])d.line(P(`M${a} ${b}L${c} ${e}`),.024,{c:'#fff',m:0,h:.8});
 clo(d,T(P('M-.11.17V-.02C-.2-.05-.2-.23 0-.23S.2-.05.11-.02V.17Z'),at(.5,-.48,45,.95)),'#e2a868',.04,.9);d.line(T(P('M-.1.0H.1'),at(.5,-.48,45,.95)),.025,{h:.97});for(const [x,y] of [[.45,-.42],[.52,-.53],[.56,-.48]])d.fill(circ(x,y,.016),{c:'#8a5524',m:0,h:.9})},.055)},
fehl:{metal:'silver',b:[.2,-.02,.95],f:w=>front(snailShape,['#222','#222'],d=>{
 d.fill(snailShape,{h:.76});d.clip(rr(-.87,.63,1.74,.22,.03),()=>{d.fill(rr(-1,.6,2,.3,0),{c:'#fff',m:0,h:.5});for(let i=0;i<17;i++)for(let j=0;j<2;j++)if((i+j)%2)d.fill(rr(-.88+i*.11,.63+j*.11,.11,.11,0),{...cut})});
 clo(d,snail,'#9be15a',.045,.72);d.clip(snail,()=>d.fill(P('M-1 .54H.44C.62.5.72.3.74.1L1 .2V.8H-1Z'),{c:'#6fbf3a',m:0,h:.6}));
 d.fill(circ(-.2,-.06,.57),{h:.9});d.fill(circ(-.2,-.06,.51),{c:'#b0124f',m:0,h:.36});const s=new Path2D();for(let i=0;i<=220;i++){const a=i*TAU*3.6/220,r=.05+i/220*.41;s[i?'lineTo':'moveTo'](-.2+r*Math.cos(a),-.06+r*Math.sin(a))}d.line(s,.088,{c:'#ff4f93',m:0,h:.62});d.line(s,.02,{c:'#ffc0d8',m:0,h:.7});
 const pf=at(-.42,-.3,-38,1);clo(d,T(rr(-.17,-.065,.34,.13,.06),pf),'#ffd9a8',.022,.92);d.fill(T(rr(-.055,-.05,.11,.1,.01),pf),{c:'#f0b070',m:0,h:.96});
 for(const [x,y,r] of [[.46,-.68,.16],[.86,-.62,.13]]){d.fill(circ(x,y,r),{h:.9});d.fill(circ(x,y,r*.8),{c:'#fff',m:0,h:.7});d.fill(circ(x+.02,y+.03,r*.34),{...cut})}
 d.fill(circ(.68,.06,.085),{...cut,c:'#7a1030'});d.fill(circ(.68,.1,.045),{c:'#ff6a8a',m:0,h:.3});d.fill(circ(.52,.0,.05),{c:'#ff9a7a',m:0,h:.8});d.fill(T(drop,at(.32,-.42,-20,.08)),{c:'#38b6ff',m:0,h:.0})},.0001)}};
// ---- the back: the outline mirrored, with name, goal and day
const edge=(d,p)=>{const mk=()=>{const c=document.createElement('canvas');c.width=c.height=S;return c.getContext('2d',{willReadFrequently:true})},a=mk(),b=mk(),r=.05*S/2.08,h=d.raw[1];a.translate(S/2,S/2);a.scale(S/2.08,S/2.08);a.fill(p);b.drawImage(a.canvas,0,0);b.globalCompositeOperation='destination-in';for(let i=0;i<24;i++)b.drawImage(a.canvas,r*Math.cos(i*TAU/24),r*Math.sin(i*TAU/24));b.globalCompositeOperation='source-in';b.fillStyle='rgb(153,153,153)';b.fillRect(0,0,S,S);d.fill(p,{h:.92});h.save();h.setTransform(1,0,0,1,0,0);h.drawImage(b.canvas,0,0);h.restore()};
const LOW={everest:.3,heavy:.25,kg:.3,h12:.1,spag:.61,hall:.1,fav:-.1,schnaps:.25,fri13:.25},SOLID=new Set(['ghost','moon','schnaps','pi','fri13','twin','opa','drama','punkt','zeit','dorn','biene','hamster','h42','silv','fehl']);
// w: {name, goal, day} for the back, and what the picture itself needs
Medals.make=(id,w,got)=>{const a=ART[id],f=a.f(w);let shape;const front=()=>{const d=f();shape=d.shape;return d};
 return {metal:a.metal,got,cols:f.cols,front,back(){if(!shape)front();const d=sheet(),p=new Path2D();p.addPath(shape,new DOMMatrix([-1,0,0,1,0,0]));d.body(p,['#fff','#fff'],.05);SOLID.has(id)?edge(d,p):d.fill(p,{h:.6});
  const e={h:.38,c:'#3b3835',m:1},wide=id==='everest'?.8:1.15,line=(t,x,y,s,o)=>{if(t)d.text(t,x,y,s,{...e,...o})},three=(x,y,m)=>{line(w.name,x,y-.12,.17,{max:m});line(w.goal,x,y+.06,.13,{w:600,max:m*.9});line(w.day,x,y+.22,.13,{w:600,max:m*.8})};
  if(a.b)three(...a.b);else if(id==='twin'){line(w.goal,.42,.43,.2,{max:.7});line(w.day,-.52,.48,.18,{max:.6})}else if(id==='opa'){line(w.name,.12,-.2,.17,{max:.95});line(w.goal,.12,-.02,.13,{w:600,max:.9});line(w.day,.12,.14,.13,{w:600,max:.8})}else if(id==='four'||id==='double')line(w.day,0,.06,.17,{max:.95});else three(0,LOW[id]||0,wide);
  if(!SOLID.has(id))d.clip(p,()=>d.line(p,.1,{h:.92}));return d}}};
Medals.ids=Object.keys(ART);
Medals.engine=engine;
// without WebGL: the drawing itself, flat
Medals.flat=(cv,m)=>{S=512;const d=m.front(),x=cv.getContext('2d'),t=METAL[m.metal].map(v=>Math.round(v*235));cv.width=cv.height=S;x.clearRect(0,0,S,S);x.drawImage(d.raw[0].canvas,0,0);
 const c=x.getImageData(0,0,S,S),k=d.raw[2].getImageData(0,0,S,S).data,a=d.raw[3].getImageData(0,0,S,S).data;for(let i=0;i<k.length;i+=4){if(k[i]>127&&c.data[i]>200)for(let j=0;j<3;j++)c.data[i+j]=t[j];c.data[i+3]=a[i+3]}x.putImageData(c,0,0)};
})();
