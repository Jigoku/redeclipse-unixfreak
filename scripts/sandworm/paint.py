# Paints the shared texture set from charts.json: a height map per chart drives the normals, creases and shading
import json, math, os, sys
import numpy as np
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
D=os.path.dirname(os.path.abspath(__file__)); J=json.load(open(D+"/charts.json")); N=J["atlas"]; PAD=J["pad"]
BODY,ACC,TEAM,NONE=0,1,2,3
MIX=np.array([(0,255,255),(0,0,255),(0,255,0),(255,255,255)],np.uint8)
def box(a,r):
    for ax in(0,1):
        p=[(0,0),(0,0)]; p[ax]=(r+1,r); c=np.cumsum(np.pad(a,p,mode="edge"),ax); n=a.shape[ax]
        a=(np.take(c,range(2*r+1,2*r+1+n),ax)-np.take(c,range(0,n),ax))/(2*r+1)
    return a
def blur(a,s): r=max(1,int(round(s*.95))); return box(box(box(a,r),r),r)
def noise(shape,cell,rng):
    h,w=shape; g=rng.random((int(h/cell)+3,int(w/cell)+3)).astype(np.float32); im=Image.fromarray(g,"F").resize((int(g.shape[1]*cell),int(g.shape[0]*cell)),Image.BICUBIC)
    return np.asarray(im)[:h,:w]
sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
class C:
    def __init__(s,n):
        c=J["charts"][n]; s.n=n; s.p=c["ppu"]; x0,x1,s0,s1=c["b"]; s.px=c["px"]; w,h=s.px[2:]; s.o=c["o"]; s.b=c["b"]
        s.X=(np.arange(w)+.5-PAD)/s.p+x0; s.S=(np.arange(h)+.5-PAD)/s.p+s0; s.X,s.S=np.meshgrid(s.X,s.S); s.A=np.abs(s.X)
        z=np.zeros((h,w)); s.h=z.copy(); s.al=z+.97; s.mix=np.zeros((h,w),int); s.sp=z+205; s.env=z+212; s.gl=z.copy(); s.dust=z.copy(); s.rng=np.random.default_rng(sum(map(ord,n)))
        s.de=s.sd(s.o) if s.o else z-99
    def sd(s,poly,mirror=False):
        """signed distance to a polygon in units, negative inside"""
        X=s.A if mirror else s.X; d=np.full(X.shape,1e9); ins=np.zeros(X.shape,bool); m=len(poly)
        for i in range(m):
            (ax,ay),(bx,by)=poly[i],poly[(i+1)%m]; ex,ey=bx-ax,by-ay; L=ex*ex+ey*ey
            if L<1e-9: continue
            t=np.clip(((X-ax)*ex+(s.S-ay)*ey)/L,0,1); d=np.minimum(d,np.hypot(X-ax-t*ex,s.S-ay-t*ey))
            if ay!=by: ins^=((ay>s.S)!=(by>s.S))&(X<(bx-ax)*(s.S-ay)/(by-ay)+ax)
        return np.where(ins,-d,d)
    def mat(s,M,mix,al,sp,env): 
        s.mix[M]=mix; s.al[M]=al; s.sp[M]=sp; s.env[M]=env
    def dark(s,al=.17,mix=ACC): s.mat(np.ones(s.h.shape,bool),mix,al,70,95)
    def accent(s): s.mat(np.ones(s.h.shape,bool),ACC,.93,34,80)
    def groove(s,d,w=.28,dep=.3,k=.72):
        s.h-=dep*np.exp(-(d/w)**2); s.al*=(1-k*np.exp(-(d/(w*.8))**2))*(1-.26*np.exp(-np.abs(d)/(w*5)))
    def line(s,pts,w=.28,dep=.3,mirror=True,k=.72):
        X=s.A if mirror else s.X; d=np.full(X.shape,1e9)
        for (ax,ay),(bx,by) in zip(pts,pts[1:]):
            ex,ey=bx-ax,by-ay; t=np.clip(((X-ax)*ex+(s.S-ay)*ey)/(ex*ex+ey*ey),0,1); d=np.minimum(d,np.hypot(X-ax-t*ex,s.S-ay-t*ey))
        s.groove(d,w,dep,k)
    def panel(s,poly,dh=.3,bev=.5,mix=None,al=None,sp=None,env=None,mirror=True,edge=True):
        d=s.sd(poly,mirror); s.h+=dh*sm(-d/bev)
        if mix is not None:
            M=d<0; s.mix[M]=mix; s.al[M]=al if al else .93
            s.sp[M]=sp if sp is not None else (205 if mix==BODY else 34); s.env[M]=env if env is not None else (212 if mix==BODY else 80)
        if edge: s.groove(d,.24,.2,.7)
        if dh>0: s.al*=1-.25*np.exp(-np.clip(d,0,9)/1.2)*(d>0)   # what stands proud shades what's round it
        else: s.al*=1-.35*np.exp(-np.clip(-d,0,9)/1.3)*(d<0)
        return d
    def bolt(s,x,y,r=.55):
        d=np.hypot(s.A-x,s.S-y)-r; s.groove(d,.16,.15,.7); s.h+=.18*sm(-d/.25); s.line([(x-r*.5,y),(x+r*.5,y)],.12,.14)
    def light(s,x,y,w,l,mirror=True):
        po=[(x-w,y-l*.6),(x-w*.6,y-l),(x+w*.6,y-l),(x+w,y-l*.6),(x+w,y+l*.6),(x+w*.6,y+l),(x-w*.6,y+l),(x-w,y+l*.6)]
        d=s.sd(po,mirror); M=(d>0)&(d<.42); s.mat(M,ACC,.3,60,90); s.groove(d-.42,.16,.2,.6)
        M=d<=0; s.mat(M,TEAM,1,40,150); s.gl[M]=235; s.h+=.2*sm(-d/.3)
    def vents(s,x,y0,y1,w,n,mirror=True):
        for i in range(n):
            y=y0+(y1-y0)*(i+.5)/n; q=(y1-y0)/n*.27; d=s.sd([(x-w,y-q),(x+w,y-q),(x+w,y+q),(x-w,y+q)],mirror); M=d<0
            s.al[M]*=.28; s.h-=.35*sm(-d/.2); s.al*=1-.3*np.exp(-np.clip(d,0,9)/.5)*(d>0)
    def plateedge(s,wear=True):
        """rounded border, and light sand wear toward the rear edge"""
        d=-s.de; s.h-=.45*(1-sm(d/.9)); s.al*=np.where(d<0,.72,1)*(1-.12*np.exp(-np.clip(d,0,9)/.5))
        if wear:
            s1=s.b[3]-1.7; rear=np.clip((s.S-s.b[2])/(s1-s.b[2]),0,1)**2; n=.6*noise(s.h.shape,s.p*1.3,s.rng)+.4*noise(s.h.shape,s.p*.35,s.rng)
            s.dust=np.maximum(s.dust,rear*sm((n+.34*np.exp(-np.clip(d,0,99)/1.1)-.60)/.3)*np.exp(-np.clip(d,0,99)/2.4)*np.where(d<0,.45,.8))
    def finish(s):
        p=s.p; h=s.h+.012*noise(s.h.shape,p*.5,s.rng)
        for sg,k in((.35,1.0),(1.1,.75),(3.0,.40)): s.al*=np.clip(1-k*np.clip(blur(h,sg*p)-h,-.12,.7),.25,1.06)
        s.al*=1-.05*noise(h.shape,p*4,s.rng)-.03*noise(h.shape,p*.6,s.rng)
        hh=blur(h,max(1,p*.05)); gy,gx=np.gradient(hh); gx*=p; gy*=p; n=np.stack([-gx,gy,np.ones_like(gx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
        u=s.dust[...,None]; rgb=np.clip(s.al,0,1)[...,None]*np.ones(3); rgb=rgb*(1-.5*u)+.5*u*(rgb*.35+.58)*np.array([1,.93,.84])
        sp=s.sp*(1-.7*s.dust)*np.clip(s.al*1.05,.2,1); env=s.env*(1-.6*s.dust)*np.clip(.3+.75*s.al,.2,1); M=s.gl>0; env[M]=60
        return s.n,s.px,rgb,np.stack([sp,s.gl,env],-1),n,MIX[s.mix]
# ---- one painter per chart
def plate(n):
    c=C(n); t=n=="tplate"; k=.9 if t else 1; E=c.b[3]-1.7 # rear edge
    c.line([(0,E*.80),(3.4*k,E*.80),(6.3*k,E*.66),(6.9*k,E*.16),(10.6,E*.10)]); c.line([(6.6*k,E*.5),(11,E*.56)]); c.line([(6.3*k,E*.66),(7.4*k,E*1.02)])
    c.panel([(7.6*k,E*.60),(11.5,E*.64),(11.5,E*.79),(8.4*k,E*.90)],-.18,.4,ACC)
    c.panel([(0-9,E*.17),(3.9*k,E*.17),(4.9*k,E*.26),(4.9*k,E*.53),(3.2*k,E*.67),(-9,E*.67)],-.55,.45,ACC,.50)
    c.vents(0,E*.24,E*.56,3.3*k,4,False); c.bolt(8.7*k,E*.26); c.bolt(8.6*k,E*.47,.42); c.light(0,E*.88,1.7,.50,False); c.plateedge(); return c
def shoulder(n):
    c=C(n); c.line([(3.6,-3),(4.6,3.2),(3.4,9)]); c.panel([(5.8,3.2),(9.1,3.2),(8.7,5.0),(6.2,5.0)],-.2,.35,ACC); c.line([(-1,3.6),(4.5,3.6)],.2); c.bolt(2.2,5.0,.45); c.plateedge(); return c
def hull(n):
    c=C(n); c.accent(); c.line([(0,23.6),(13,23.6)]); c.line([(0,18),(13,18)]); c.line([(6.3,18),(6.3,23.6),(4.6,31)]); c.panel([(-9,25.3),(3.3,25.3),(2.5,28),(-9,28)],-.25,.4,ACC,.55); c.bolt(8.6,26.6,.6)
    d=c.b[3]-c.S; c.h-=.4*(1-sm(d/.8)); e=noise(c.h.shape,c.p*1.3,c.rng)*.6+.4*noise(c.h.shape,c.p*.35,c.rng); c.dust=sm((e+.3*np.exp(-d/1.2)-.58)/.3)*np.exp(-np.clip(d,0,99)/2.8); return c
def ball(n):
    c=C(n); c.dark(.26); w=2*math.pi*c.S/2.06; c.h+=.45*np.sin(w); c.al*=.62+.38*np.sin(w); c.al*=.75+.25*sm((c.S-8)/10); return c
def cup(n): c=C(n); c.dark(.10); c.sp[:]=20; c.env[:]=20; c.h+=.3*np.sin(c.S*1.5); return c
def casing(n):
    c=C(n); c.line([(0,6.2),(7.4,6.2),(10.2,9.6),(10.2,16.4),(12.6,19),(12.6,24)]); c.line([(10.2,12),(21,10.4)]); c.line([(7.4,6.2),(8.4,-1)]); c.line([(3.9,20.4),(3.9,15.8),(10.2,15.8)],.22)
    c.panel([(12.3,12.9),(18.4,12.1),(17.4,17.4),(14.1,18.2)],-.45,.5,ACC,.60); c.vents(15.3,13.4,17.0,1.9,3); c.panel([(-9,7.6),(6.3,7.6),(8.3,10.0),(8.3,14.1),(-9,14.1)],.35,.6); c.panel([(-9,9.2),(4.0,9.2),(4.9,10.4),(4.9,12.4),(-9,12.4)],-.4,.4,ACC,.6)
    c.bolt(6.7,11.2); c.bolt(13.6,3.6); c.bolt(16.6,8.2,.45); c.light(7.4,18.2,1.5,.5); c.plateedge(); return c
def hinge(n):
    c=C(n); c.dark(.42); c.sp[:]=150; c.env[:]=150
    for x in(2.4,5.2): c.line([(x,-2),(x,14)],.35,.35)
    return c
def jaw(n):
    c=C(n); E=50.6
    hw=lambda y:np.interp(y,[p[1] for p in sorted(R,key=lambda p:p[1])],[p[0] for p in sorted(R,key=lambda p:p[1])]); R=[p for p in c.o if p[0]>.2]
    def rim(off,y0,y1,m=14): return [(max(hw(y)-off,.1),y) for y in np.linspace(y0,y1,m)]
    c.line(rim(3.0,9.5,44)); c.line([(hw(9.5)-3,9.5),(27,6)])
    # accent teeth-guard along the edge, in blocks
    for a,b in((11,18.5),(20,27),(28.5,34.5),(36,41)): c.panel(rim(2.5,a,b,6)+rim(.75,b-.8,a+.8,6),.22,.4,ACC)
    c.line([(0,3.0),(9,3.0),(11.6,5.4),(20,5.4)]); c.line([(4.9,3),(4.9,48)],.3,.3); c.panel([(6.6,-1),(17,-1),(15.6,2.7),(12.4,3.6),(10.2,1.7),(6.6,1.7)],-.35,.4,ACC,.7)
    c.bolt(18.4,2.6); c.bolt(7.0,4.4,.5); c.light(21.2,7.4,1.5,.5)
    c.line([(4.9,36.5),(hw(38.5)-3,38.5)]); c.line([(4.9,38.0),(hw(40)-3,40)],.18,.2); c.plateedge(); return c
def jawin(n):
    c=C(n); c.dark(.20); y=c.S-.35*c.A; w=2*math.pi*y/4.2; c.h+=.55*sm(np.sin(w)*1.6); c.al*=.62+.5*sm(np.sin(w)*1.4); c.line([(0,0),(0,52)],.7,.6); c.line([(3,0),(1.2,46)],.3,.3); return c
def spine(n):
    c=C(n); c.accent(); E=48.7-1.7
    for y,k in((9,1),(17,.96),(25.5,.9),(33.5,.8),(40.5,.6)): c.line([(0,y+1.6),(6*k,y)],.30,.4); c.line([(0,y+2.6),(6*k,y+1)],.16,.2)
    c.panel([(-9,4.4),(1.9,4.4),(2.4,5.4),(1.9,8.6),(-9,8.6)],-.35,.4,ACC,.5); c.light(0,6.4,.75,1.35,False)
    for y,x in((14.2,3.1),(22.4,2.9),(30.6,2.4)): c.bolt(x,y,.42)
    c.plateedge(); return c
def cheek(n):
    c=C(n); cx=0; L=c.line
    L([(-6.2,12),(2.6,10.4),(5.2,13.2),(4.4,23),(1.4,26.5),(-4.6,25.5)],mirror=False); L([(2.6,10.4),(3.0,6)],mirror=False); L([(1.4,26.5),(.8,35)],mirror=False); L([(-8,18),(-5.6,18)],mirror=False)
    c.panel([(-3.6,13.6),(1.9,12.6),(3.4,14.3),(2.9,20.4),(.6,22.6),(-3.0,22.0)],-.5,.5,ACC,.6,mirror=False); c.vents(-.2,14.6,21.2,2.2,5,False)
    c.X0=c.A; c.A=c.X+20
    c.bolt(20-4.4,9.2,.5); c.bolt(20+5.2,9.6,.5); c.bolt(20-1.9,28.6,.42); c.A=c.X0; c.plateedge(); return c
def hood(n):
    c=C(n); c.line([(3.4,-3),(4.2,9),(2.6,23)]); c.line([(4.2,9),(11,7)]); c.panel([(-9,3),(2.1,3),(2.9,9.5),(1.9,16.4),(-9,16.4)],.3,.5,ACC); c.panel([(5.2,10.6),(7.3,10.2),(6.3,17.4),(4.5,17.6)],-.3,.4,ACC); c.bolt(6.4,4.2,.5); c.plateedge(); return c
def socket(n): c=C(n); c.dark(.14); M=c.S<1.6; c.al[M]=.34; c.sp[M]=160; c.env[M]=150; return c
def throat(n):
    c=C(n); c.dark(.13); c.al*=np.clip(1.25-c.S/34,.25,1.3)
    for y in(4.0,9.3,15.4,20.8): c.line([(0,y),(13,y)],.9,.6)
    M=c.S<2.3; c.al[M]=.40; c.sp[M]=150; c.env[M]=150; c.line([(0,2.35),(13,2.35)],.3,.3); c.bolt(4,1.2,.5); c.bolt(9.5,1.2,.5); return c
def tooth(n): c=C(n); c.mat(c.h<9,NONE,.62,235,215); c.al*=.35+.75*sm((c.S+.4)/3.2); return c
def drill(n):
    c=C(n); c.mat(c.h<9,NONE,.66,225,205); R0=17.4*np.clip((50.5-c.S)/50.5,.004,1)**.82; f=c.X/(R0*2*math.pi/6) # -1 and 1 are the cutting edge
    e=1-np.abs(f); c.al*=.50+.50*sm(np.abs(f+.42)/.55); c.h+=.35*sm(e/.10); c.al*=1+.45*np.exp(-np.clip(e,0,9)/.07)
    for y in(9,19,28.5,37): c.line([(0,y+2),(20,y-2)],.22,.25)
    c.dust=.35*sm((noise(c.h.shape,c.p*1.6,c.rng)-.66)/.25); return c
F=dict(plate=plate,tplate=plate,shoulder=shoulder,hull=hull,ball=ball,cup=cup,casing=casing,hinge=hinge,jaw=jaw,jawin=jawin,spine=spine,cheek=cheek,hood=hood,socket=socket,throat=throat,tooth=tooth,drill=drill)
def run(n): return F[n](n).finish()
if __name__=="__main__":
    dif=np.ones((N,N,3)); msk=np.zeros((N,N,3)); msk[...,0]=34; msk[...,2]=80; nor=np.zeros((N,N,3)); nor[...,2]=1; mx=np.zeros((N,N,3),np.uint8); mx[:]=MIX[0]
    with ProcessPoolExecutor(8) as ex:
        for n,(x,y,w,h),a,b,c,d in ex.map(run,J["charts"]): sl=np.s_[y:y+h,x:x+w]; dif[sl]=a; msk[sl]=b; nor[sl]=c; mx[sl]=d
    ao=np.asarray(Image.open(D+"/ao.png").convert("L").resize((N,N),Image.BICUBIC))/255.; cover=np.zeros((N,N),bool)
    for c in J['charts'].values(): x,y,w,h=c['px']; cover[y:y+h,x:x+w]=True
    k=np.where(cover,np.clip(.42+.66*ao,0,1),1); glow=msk[...,1]>0; k[glow]=1; dif*=k[...,None]
    O=D+"/tex/"; os.makedirs(O,exist_ok=True); sv=lambda a,n:Image.fromarray(np.clip(a,0,255).round().astype(np.uint8)).save(O+n)
    sv(dif*255,"diffuse.png"); sv(msk,"mask.png"); sv(nor*127.5+127.5,"norm.png"); Image.fromarray(np.dstack([mx,np.full((N,N),255,np.uint8)])).save(O+"mixer.png")
    # the lens: pale, with an aperture that still shows at full glow
    n=256; y,x=np.mgrid[0:n,0:n]; x=(x+.5)/n*2-1; y=(y+.5)/n*2-1; r=np.hypot(x,y); a=np.arctan2(y,x); v=np.full((n,n),.97)
    v*=1-.55*np.exp(-((r-.66)/.045)**2); v*=1-.30*np.exp(-((((a+r*1.5)%(math.pi/4))-math.pi/8)/.06)**2)*((r>.30)&(r<.64)); v*=1-.45*np.exp(-((r-.28)/.035)**2); v*=1-.5*sm((r-.86)/.12)
    sv(np.repeat(v[...,None],3,2)*255,"eyes.png"); e=np.zeros((n,n,3)); e[...,0]=120; e[...,1]=255; sv(e,"eyesmask.png")
    W=Image.new("RGB",(1600,1600))
    for i,f in enumerate(("diffuse","mixer","norm","mask")): W.paste(Image.open(O+f+".png").convert("RGB").resize((800,800),Image.LANCZOS),((i%2)*800,(i//2)*800))
    W.save(D+"/tex_sheet.png"); print("painted")
