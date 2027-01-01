# Sandworm kit: geometry, UV charts, rigs, actions, IQE export and an AO bake. Worm axis is +Y (tail-ward), up is +Z
import bpy, math, sys, os, json
from mathutils import Vector, Matrix
OUT=os.path.dirname(os.path.abspath(__file__))
sys.path.append(OUT)
from export_iqe import export_scene_to_iqe, set_linear
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; pi=math.pi; ATLAS=2048
SPACING=40.0; H=-44.0; JAW=43.0
MAT={n:bpy.data.materials.new(n) for n in("body","eyes")}
# name: px per unit, bounds (x0,x1,s0,s1) in units, and the plate's outline
CH={}
# LOD 0 lays out the charts; 1 and 2 (the argument after --) reuse that layout with coarser grids
LOD=int(sys.argv[sys.argv.index("--")+1]) if "--" in sys.argv else 0
LAY={} # name: pixel origin, filled by layout()
PPU=dict(jaw=19,jawin=9,plate=21,shoulder=21,hull=14,ball=16,cup=6,spine=19,cheek=19,casing=19,throat=10,tooth=12,hood=16,socket=10,hinge=14,drill=17,tplate=19,ring=10)
def P(r,y,t): return Vector((r*math.sin(t),y,r*math.cos(t)))
class Prof:
    def __init__(s,p):
        s.p=p; s.L=[0]
        for a,b in zip(p,p[1:]): s.L.append(s.L[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
        s.len=s.L[-1]
    def at(s,f):
        d=max(0,min(1,f))*s.len
        for i in range(len(s.p)-1):
            if d<=s.L[i+1]+1e-6:
                k=(d-s.L[i])/(s.L[i+1]-s.L[i]); a,b=s.p[i],s.p[i+1]; return a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k
        return s.p[-1]
class Piece:
    def __init__(s,name): s.name=name; s.v=[]; s.bone=[]; s.f=[]; s.uv=[]; s.ch=[]; s.part=[]; s.prim=[]
    def vert(s,co,bone): s.v.append(co); s.bone.append(bone); return len(s.v)-1
    def face(s,vs,uvs,ch,part,prim,out):
        # wind the face so it looks along `out`
        a,b,c=[s.v[i] for i in vs[:3]]; n=(b-a).cross(c-a)
        if len(vs)==4: n=(s.v[vs[2]]-a).cross(s.v[vs[3]]-s.v[vs[1]])
        if n.dot(out)<0: vs=vs[::-1]; uvs=uvs[::-1]
        s.f.append(vs); s.uv.append(uvs); s.ch.append(ch); s.part.append(part); s.prim.append(prim)
        if prim and ch!="eye" and not LOD:
            c=CH.setdefault(ch,dict(b=[1e9,-1e9,1e9,-1e9],o=[])); B=c["b"]
            for x,y in uvs: B[0]=min(B[0],x); B[1]=max(B[1],x); B[2]=min(B[2],y); B[3]=max(B[3],y)
    def tris(s): return sum(len(f)-2 for f in s.f)
def plate(pc,ch,prof,t,w,th,bone,part,nu=4,nv=3,dr=0,start=lambda u:0,tip=lambda u:1,prim=True,mir=1,slant=.35,inner=None,wallskip=()):
    if LOD: nu=max(2,round(nu*(.7,.4)[LOD-1])); nv=max(1,round(nv*(.58,.42)[LOD-1]))
    pr=Prof(prof); G=[]; UV=[]
    for j in range(nv+1):
        g=[];q=[]
        for i in range(nu+1):
            u=-1+2*i/nu; f=start(u)+(tip(u)-start(u))*j/nv; y,r=pr.at(f); a=u*w(f)
            g.append(pc.vert(P(r+dr,y,t+a),bone)); q.append((mir*a*(r+dr),f*pr.len))
        G.append(g); UV.append(q)
    for j in range(nv):
        for i in range(nu):
            vs=[G[j][i],G[j][i+1],G[j+1][i+1],G[j+1][i]]; c=sum((pc.v[k] for k in vs),Vector())/4
            pc.face(vs,[UV[j][i],UV[j][i+1],UV[j+1][i+1],UV[j+1][i]],ch,part,prim,Vector((c.x,0,c.z)))
    loop=[(0,i) for i in range(nu)]+[(j,nu) for j in range(nv)]+[(nv,i) for i in range(nu,0,-1)]+[(j,0) for j in range(nv,0,-1)]
    pts=[Vector(UV[j][i]) for j,i in loop]; n=len(loop); cen=sum(pts,Vector((0,0)))/n
    if prim and not LOD: CH[ch]["o"]=[tuple(p) for p in pts]
    sgn=1 if sum(pts[k].x*pts[(k+1)%n].y-pts[(k+1)%n].x*pts[k].y for k in range(n))>0 else -1
    if LOD==2 and not inner: return
    low=[];luv=[];tops=[]
    for k,(j,i) in enumerate(loop):
        a,b=pts[k-1],pts[k]; c=pts[(k+1)%n]; d=Vector((0,0))
        for e in(b-a,c-b):
            if e.length>1e-4: e=e.normalized(); d+=Vector((e.y,-e.x))*sgn
        d=d.normalized() if d.length>1e-4 else (b-cen).normalized()
        top=pc.v[G[j][i]]; rad=Vector((top.x,0,top.z)).normalized() if inner is None else (Vector((top.x,0,top.z)).normalized())
        tang=Vector((math.cos(math.atan2(top.x,top.z)),0,-math.sin(math.atan2(top.x,top.z))))*mir
        tops.append(G[j][i]); low.append(pc.vert(top-rad*min(th,Vector((top.x,0,top.z)).length*.8)+(tang*d.x+Vector((0,1,0))*d.y)*th*slant,bone)); luv.append(tuple(b+d*th))
    mid=sum((pc.v[k] for k in tops),Vector())/n
    for k in range(n):
        m=(k+1)%n
        if (loop[k][0]==0 and loop[m][0]==0 and "start" in wallskip): continue
        if (pc.v[tops[k]]-pc.v[tops[m]]).length<1e-3: continue
        c=(pc.v[tops[k]]+pc.v[tops[m]])/2; out=c-mid; rad=Vector((c.x,0,c.z)).normalized(); out-=rad*out.dot(rad)
        e=pc.v[tops[m]]-pc.v[tops[k]]; nn=e.cross(rad); nn=nn if nn.dot(out)>0 else -nn
        pc.face([tops[k],tops[m],low[m],low[k]],[tuple(pts[k]),tuple(pts[m]),luv[m],luv[k]],ch,part,prim,nn)
    if inner: # closes the plate with a lining that shares the wall's lower edge
        L={loop[k]:low[k] for k in range(n)}; I=[];Q=[]
        for j in range(nv+1):
            g=[];q=[]
            for i in range(nu+1):
                u=-1+2*i/nu; f=start(u)+(tip(u)-start(u))*j/nv; y,r=pr.at(f); a=u*w(f); rr=max(r+dr-th,.2*(r+dr))
                g.append(L[(j,i)] if (j,i) in L else pc.vert(P(rr,y,t+a),bone)); q.append((mir*a*(r+dr),f*pr.len))
            I.append(g); Q.append(q)
        for j in range(nv):
            for i in range(nu):
                vs=[I[j][i],I[j][i+1],I[j+1][i+1],I[j+1][i]]; c=sum((pc.v[k] for k in vs),Vector())/4
                pc.face(vs,[Q[j][i],Q[j][i+1],Q[j+1][i+1],Q[j+1][i]],inner,part,prim,-Vector((c.x,0,c.z)))
def ring(pc,ch,prof,bone,part,sec=6,seg=4,inward=False,yoff=None,yrow=-1,prim=True,s0=0,t0=0,cap=False):
    """a tube around Y; the chart holds one sector, repeated. yoff(k) moves the last row per vertex of a sector"""
    seg=max(2,seg-LOD); n=sec*seg; pr=Prof(prof); R=[]; L=pr.L
    if (LOD==1 and len(prof)==5) or (LOD==2 and len(prof)>3): keep=[0]+list(range(2 if len(prof)!=3 else 1,len(prof)-1,2))+[len(prof)-1]; keep=sorted(set(keep)); prof=[prof[i] for i in keep]; L=[L[i] for i in keep]
    for j,(y,r) in enumerate(prof):
        R.append([pc.vert(P(r,y+(yoff(i%seg) if yoff and j==yrow%len(prof) else 0),t0+2*pi*(i-seg/2)/n),bone) for i in range(n)])
    def uv(j,k): r=max(prof[j][1],.001); return ((k-seg/2)*2*pi/n*r,s0+L[j])
    for j in range(len(prof)-1):
        dy,dr=prof[j+1][0]-prof[j][0],prof[j+1][1]-prof[j][1]
        for i in range(n):
            k=i%seg; vs=[R[j][i],R[j][(i+1)%n],R[j+1][(i+1)%n],R[j+1][i]]; c=sum((pc.v[q] for q in vs),Vector())/4
            rad=Vector((c.x,0,c.z)).normalized(); out=rad*abs(dy)+Vector((0,-dr*(1 if dy>=0 else -1),0))
            if inward: out=-out
            if abs(dy)<1e-6: out=Vector((0,-1,0)) # the throat's lip, facing the front
            pc.face(vs,[uv(j,k),uv(j,k+1),uv(j+1,k+1),uv(j+1,k)],ch,part,prim and i<seg,out)
    if cap is not False:
        y,d=cap; ce=pc.vert(Vector((0,y,0)),bone)
        for i in range(n):
            k=i%seg; a=uv(len(prof)-1,k); b=uv(len(prof)-1,k+1); pc.face([R[-1][i],R[-1][(i+1)%n],ce],[a,b,(0,a[1]+prof[-1][1])],ch,part,prim and i<seg,Vector((0,d,0)))
    return R
def spike(pc,base,tip,rad,bone,part,side,prim=False,n=4):
    d=(tip-base).normalized(); a=side.normalized(); b=d.cross(a); L=(tip-base).length
    if LOD: n=3
    vs=[pc.vert(base+(a*math.cos(2*pi*i/n)*rad+b*math.sin(2*pi*i/n)*rad*.8),bone) for i in range(n)]; t=pc.vert(tip,bone)
    for i in range(n):
        m=(i+1)%n; c=(pc.v[vs[i]]+pc.v[vs[m]])/2-base
        pc.face([vs[i],vs[m],t],[(-1,0),(1,0),(0,6)],"tooth",part,prim and i==0,c)
# ---- shared parts
def front(pc,bone,pr):
    """ball and shoulder, centred on the front joint at the origin; the ball slides inside the sheath ahead"""
    R=18.9; pol=[118,98,80,65]
    p=[(R*math.cos(math.radians(a)),R*math.sin(math.radians(a))) for a in pol]+[(15.2,17.4)]
    ring(pc,"ball",p,bone,"ball",prim=pr)
    for k in range(6):
        plate(pc,"shoulder",[(17.0,19.7),(18.9,21.2),(22.6,21.7)],k*pi/3,lambda f:.495,2.2,bone,"shoulder",nv=2,prim=pr and k==0,tip=lambda u:1-.12*(abs(u)>.9),slant=.3)
def sheath(pc,j,bone,pr):
    """hull, rim and armour of the flared skirt round a rear joint at y=j, and the socket inside"""
    rim=lambda k:-1.5 if k==0 else 0
    out=[(j-25.3,17.1),(j-14,19.9),(j-2,21.4),(j+6.2,24.0)]
    ring(pc,"hull",out,bone,"skirt",yoff=rim,prim=pr)
    ring(pc,"cup",[(j+6.2,24.0),(j+5.8,22.9),(j-8,20.3),(j-17,12.2)],bone,"skirt",yoff=rim,yrow=0,inward=True,prim=pr,cap=(j-20.6,1))
    for k in range(6):
        plate(pc,"plate",[(j-16.6,21.3),(j-12,22.0),(j-4,22.8),(j+2.4,24.4)],k*pi/3,lambda f:.485-.035*f,1.7,bone,"skirt",nu=4,nv=3,prim=pr and k==0,
              tip=lambda u:1-.20*(abs(u)>.9),start=lambda u:.06*(abs(u)>.9))
def body():
    pc=Piece("body"); front(pc,"Root",True); sheath(pc,SPACING,"Root",True)
    return pc
def jawprof(): return [(H-z,24.6*max(0,1-(z/JAW)**1.6)**.9+.55) for z in [JAW*i/14 for i in range(15)]]
PET=[];RINGS=[("Ring1",2.0,15,20.9,14.7),("Ring2",7.2,14,20.3,14.5),("Ring3",12.4,12,18.2,10.8),("Ring4",17.0,9,14,6.6)]
def head():
    pc=Piece("head"); sheath(pc,0,"Root",False)
    ring(pc,"casing",[(-23.6,18.4),(-34,23.2),(H,23.6)],"Root","casing",prim=False)
    ring(pc,"throat",[(H,23.6),(H,21.2),(H+8.5,20.4),(H+14,17.5),(H+21,7.5)],"Root","throat",inward=True,cap=(H+22.5,-1))
    for nme,dy,n,ro,ri in RINGS:
        if LOD==2 and nme in("Ring3","Ring4"): continue
        for i in range(n):
            t=2*pi*(i+.5*(int(nme[-1])%2))/n; spike(pc,P(ro+.5,H+dy+1.2,t),P(ri,H+dy-.6,t),2.15,nme,"teeth",Vector((0,1,0)),prim=(i==0 and nme=="Ring1"))
    jp=jawprof()
    for k in range(3):
        t=k*2*pi/3; b=f"Petal{k+1}"; p0=k==0
        plate(pc,"casing",[(-22.6,20.6),(-31,24.9),(-41.4,26.1)],t,lambda f:.70,2.2,"Root","casing",nu=6,nv=2,prim=p0,tip=lambda u:1-.10*(abs(u)>.9))
        # hinge drum
        c=P(24.2,H+1.1,t); ax=Vector((math.cos(t),0,-math.sin(t))); rad=P(1,0,t); n=6 if LOD else 8; A=[];B=[]
        if LOD==2: n=0
        for i in range(n):
            a=2*pi*i/n; o=rad*math.cos(a)*1.9+Vector((0,1,0))*math.sin(a)*1.9; A.append(pc.vert(c-ax*8+o,"Root")); B.append(pc.vert(c+ax*8+o,"Root"))
        for i in range(n):
            m=(i+1)%n; mid=(pc.v[A[i]]+pc.v[B[m]])/2-c; pc.face([A[i],B[i],B[m],A[m]],[(-8,i*11.6/n),(8,i*11.6/n),(8,(i+1)*11.6/n),(-8,(i+1)*11.6/n)],"hinge","hinge",p0,mid)
        for Q,s in(((A,-1),(B,1)) if not LOD else ()):
            e=pc.vert(c+ax*8.01*s,"Root")
            for i in range(n): pc.face([Q[i],Q[(i+1)%n],e],[(s*8,i*11.6/n),(s*8,(i+1)*11.6/n),(s*6.8,(i+.5)*11.6/n)],"hinge","hinge",False,ax*s)
        st=lambda u:.15*max(0,(abs(u)-.55)/.45)**1.2
        plate(pc,"jaw",jp,t,lambda f:1.036,2.3,b,"jaw",nu=10,nv=9,prim=p0,start=st,inner="jawin",slant=-.12)
        plate(pc,"spine",jp,t,lambda f:.20-.03*f,1.7,b,"jaw",nu=2,nv=7,dr=1.35,prim=p0,start=lambda u:.05+.03*abs(u),tip=lambda u:.93-.03*abs(u))
        for sg in((1,-1) if LOD<2 else ()):
            plate(pc,"cheek",jp,t+sg*.575,lambda f:.285,1.5,b,"jaw",nu=3,nv=4,dr=1.15,prim=p0 and sg==1,mir=sg,
                  start=lambda u,sg=sg:.10+.10*max(0,u*sg),tip=lambda u,sg=sg:.66-.13*max(-.34,u*sg))
        pr=Prof(jp)
        for i in range((5,5,0)[LOD]):
            for sg in(1,-1):
                f=.20+.145*i; y,r=pr.at(f); tt=t+sg*.90; a=P(r-1.9,y,tt); spike(pc,a,P((r-1.9)*.60,y-2.2+.3*i,tt-sg*.10),1.55-.14*i,b,"teeth",Vector((0,1,0)))
        # eye, hooded, between two jaws
        te=t+pi/3; R=(Matrix.Rotation(te,4,'Y')@Matrix.Rotation(.80,4,'X')); ce=P(26.3,H+4.2,te); w,s=1.38,5.3; n=(12,8,6)[LOD]
        def ring_(sc_,z): return [pc.vert(ce+(R@Vector((w*s*sc_*math.cos(2*pi*i/n),s*sc_*math.sin(2*pi*i/n),z))),"Root") for i in range(n)]
        def euv(sc_,i): return (.5+.5*sc_*math.cos(2*pi*i/n),.5+.5*sc_*math.sin(2*pi*i/n))
        o,m_=ring_(1,0),ring_(.62,1.5); top=pc.vert(ce+(R@Vector((0,0,2.0))),"Root"); up=(R@Vector((0,0,1)))
        for i in range(n):
            q=(i+1)%n; pc.face([o[i],o[q],m_[q],m_[i]],[euv(1,i),euv(1,q),euv(.62,q),euv(.62,i)],"eye","eyes",False,up); pc.face([m_[i],m_[q],top],[euv(.62,i),euv(.62,q),(.5,.5)],"eye","eyes",False,up)
        a_,b_,c_=ring_(1.0,-.5),ring_(1.17,.5),ring_(.5,-8.5)
        for X,Y,s_ in((a_,b_,0),(b_,c_,1.6)):
            if LOD==2 and s_: continue # its back would show through the coarser hood
            for i in range(n):
                q=(i+1)%n; mid=(pc.v[X[i]]+pc.v[Y[q]])/2-ce; zz=up if s_==0 else mid-up*mid.dot(up)
                L=1.6 if s_==0 else 9; pc.face([X[i],X[q],Y[q],Y[i]],[(0,s_),(3,s_),(3,s_+L),(0,s_+L)],"socket","socket",p0 and i==0,zz)
        plate(pc,"hood",[(-25,21.5),(-31,28.6),(-36,33.2),(-44,34.0)],te,lambda f:.33-.07*f,1.7,"Root","hood",nu=4,nv=3,prim=p0,inner="jawin",tip=lambda u:1-.11*abs(u)**1.5)
    return pc
def tail():
    pc=Piece("tail"); front(pc,"Root",False)
    ring(pc,"hull",[(14.7,17.1),(38,16.6),(38.6,10.5)],"Root","tail",prim=False)
    for k in range(6):
        plate(pc,"tplate",[(23.2,21.3),(31,20.2),(40,17.6)],k*pi/3,lambda f:.485-.05*f,1.7,"Root","tail",nv=2,prim=k==0,tip=lambda u:1-.22*(abs(u)>.9),start=lambda u:.06*(abs(u)>.9))
    # drill: three flutes with a sharp leading edge, twisting to a point
    rows=(10,6,4)[LOD]; y0,y1=35,84; seg=4; n=12; fac=[1.0,.64,.70,.84]; R=[]; U=[]
    for j in range(rows):
        f=(j/rows)**.9; y=y0+(y1-y0)*f; r=17.4*(1-f)**.82; tw=1.9*pi*f
        R.append([pc.vert(P(r*fac[i%4],y,tw+2*pi*i/n),"Root") for i in range(n)]); U.append((r,y-y0))
    tipv=pc.vert(Vector((0,y1+1.5,0)),"Root")
    for j in range(rows-1):
        for i in range(n):
            k=i%4; q=(i+1)%n; u=lambda jj,kk:((kk-2)*2*pi/n*U[jj][0],U[jj][1]); vs=[R[j][i],R[j][q],R[j+1][q],R[j+1][i]]; c=sum((pc.v[z] for z in vs),Vector())/4
            pc.face(vs,[u(j,k),u(j,k+1),u(j+1,k+1),u(j+1,k)],"drill","tail",i<4,Vector((c.x,0,c.z)))
    for i in range(n):
        k=i%4; c=pc.v[R[-1][i]]; r=U[-1]; pc.face([R[-1][i],R[-1][(i+1)%n],tipv],[((k-2)*.52*r[0],r[1]),((k-1)*.52*r[0],r[1]),(0,y1-y0+1.5)],"drill","tail",i<4,Vector((c.x,0,c.z)))
    return pc
PAD=6
def layout():
    """skyline-pack the charts, largest scale that fits"""
    import numpy as np
    base=dict(PPU)
    for k in [1.2-.02*i for i in range(40)]:
        it=[]; LAY.clear()
        for n,c in CH.items():
            b=c["b"]; p=PPU[n]=round(base[n]*k,2); it.append((math.ceil((b[3]-b[2])*p)+2*PAD,math.ceil((b[1]-b[0])*p)+2*PAD,n))
        it.sort(reverse=True); sky=np.zeros(ATLAS,int); ok=True
        for h,w,n in it:
            if w>ATLAS: ok=False; break
            best=min(((int(sky[x:x+w].max()),x) for x in range(0,ATLAS-w+1,4)))
            if best[0]+h>ATLAS: ok=False; break
            LAY[n]=(best[1],best[0],w,h); sky[best[1]:best[1]+w]=best[0]+h
        if ok: print("[layout] scale %.2f"%k); return
    raise SystemExit("charts do not fit")
def touv(ch,x,s):
    if ch=="eye": return (x,s)
    b=CH[ch]["b"]; p=PPU[ch]; ox,oy=LAY[ch][:2]
    return ((ox+PAD+(x-b[0])*p)/ATLAS,1-(oy+PAD+(s-b[2])*p)/ATLAS)
def toobj(pc):
    me=bpy.data.meshes.new(pc.name); me.from_pydata(pc.v,[],pc.f); o=bpy.data.objects.new(pc.name,me); sc.collection.objects.link(o)
    me.materials.append(MAT["body"]); me.materials.append(MAT["eyes"])
    uv=me.uv_layers.new(name="UVMap"); bk=me.uv_layers.new(name="bake")
    for p,u,c,pr in zip(me.polygons,pc.uv,pc.ch,pc.prim):
        p.material_index=1 if c=="eye" else 0
        for li,(x,s) in zip(p.loop_indices,u):
            q=touv(c,x,s); uv.data[li].uv=q; bk.data[li].uv=q if pr else (q[0]+3,q[1])
    parts=sorted(set(pc.part)); at=me.attributes.new("part","INT","FACE")
    for i,x in enumerate(pc.part): at.data[i].value=parts.index(x)
    o["parts"]=parts
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(33)); uv.active=True; uv.active_render=True
    for b in sorted(set(pc.bone)):
        g=o.vertex_groups.new(name=b); g.add([i for i,x in enumerate(pc.bone) if x==b],1,"REPLACE")
    return o
def rig(o,bones):
    ar=bpy.data.armatures.new(o.name+"_rig"); ro=bpy.data.objects.new(o.name+"_rig",ar); sc.collection.objects.link(ro)
    bpy.context.view_layer.objects.active=ro; bpy.ops.object.mode_set(mode="EDIT")
    for n,(h,t) in bones.items():
        e=ar.edit_bones.new(n); e.head=h; e.tail=t; e.roll=0
        if n!="Root": e.parent=ar.edit_bones["Root"]
    bpy.ops.object.mode_set(mode="OBJECT"); o.parent=ro; m=o.modifiers.new("Armature","ARMATURE"); m.object=ro
    for b in ro.pose.bones: b.rotation_mode="XYZ"
    return ro
Y=Vector((0,6,0)); O=Vector()
if LOD:
    K=json.load(open(OUT+"/charts.json"))["charts"]
    for n,c in K.items(): CH[n]=dict(b=c["b"],o=c["o"]); LAY[n]=c["px"]; PPU[n]=c["ppu"]
bp,hp,tp=body(),head(),tail()
if not LOD: layout()
SUF=f"_lod{LOD}" if LOD else ""
bo,ho,to=toobj(bp),toobj(hp),toobj(tp)
br=rig(bo,dict(Root=(O,Y),Link=(Vector((0,SPACING,0)),Vector((0,SPACING+6,0))))); tr=rig(to,dict(Root=(O,Y)))
hb=dict(Root=(O,Y),Link=(O,Y))
for n,dy,*_ in RINGS: hb[n]=(Vector((0,H+dy,0)),Vector((0,H+dy+4,0)))
for k in range(3):
    t=k*2*pi/3; h=P(24.2,H+1.1,t); hb[f"Petal{k+1}"]=(h,h+Vector((math.cos(t),0,-math.sin(t)))*6)
hr=rig(ho,hb)
# which way a jaw opens: its tip has to move outward
m=hr.data.bones["Petal1"].matrix_local; SG=1
q=m@Matrix.Rotation(.5,4,'Y')@m.inverted()@Vector((0,H-JAW,0)); SG=1 if q.z>0 else -1; print("[rig] open sign",SG)
OPEN=math.radians(84); D=math.radians
def act(name,keys,rings,linear=()):
    """keys: frame -> jaw angle (or 3 of them). rings: turn of each ring over the action, in teeth"""
    hr.animation_data_create(); a=bpy.data.actions.new(name); a.use_fake_user=True; hr.animation_data.action=a
    last=max(keys)
    for f,v in keys.items():
        for k in range(3):
            b=hr.pose.bones[f"Petal{k+1}"]; b.rotation_euler=(0,SG*(v[k] if isinstance(v,tuple) else v),0); b.keyframe_insert("rotation_euler",frame=f)
    for (n,dy,c,*_),tt in zip(RINGS,rings):
        b=hr.pose.bones[n]
        for f in(0,last): b.rotation_euler=(0,2*pi/c*tt*f/last,0); b.keyframe_insert("rotation_euler",frame=f)
    set_linear(a)
def wave(f,n): return tuple(D(2.2)*(1-math.cos(2*pi*f/n))*(1+.35*math.sin(2*pi*(2*f/n)+k*2*pi/3)) for k in range(3))
N=90; act("idle",{f:wave(f,N) for f in range(0,N+1,5)},(2,-2,2,-2))
ease=lambda x:1-(1-x)**3
op={f:OPEN*ease(f/16)*1.05 for f in range(0,17,2)}; op[19]=OPEN*.985; op[22]=OPEN; act("open",op,(3,-3,3,-3))
act("bite",{0:OPEN,2:OPEN*1.06,4:OPEN*.72,6:OPEN*.2,7:0,9:D(5),11:D(1),13:0},(3,-3,3,-3))
export_scene_to_iqe(OUT+"/head"+SUF+".iqe",[ho],hr,actions=["idle","open","bite"],fps=30,loops=["idle"])
export_scene_to_iqe(OUT+"/body"+SUF+".iqe",[bo],br); export_scene_to_iqe(OUT+"/tail"+SUF+".iqe",[to],tr)
if LOD: bpy.ops.wm.save_as_mainfile(filepath=OUT+f"/kit_lod{LOD}.blend"); print("[done]"); sys.exit()
json.dump(dict(atlas=ATLAS,pad=PAD,charts={n:dict(ppu=PPU[n],b=c["b"],o=c["o"],px=LAY[n]) for n,c in CH.items()}),open(OUT+"/charts.json","w"))
hr.animation_data.action=None
for b in hr.pose.bones: b.matrix_basis.identity()
# ---- AO bake, each chart from its first copy only
img=bpy.data.images.new("ao",1024,1024); 
for mt in MAT.values():
    mt.use_nodes=True; n=mt.node_tree.nodes.new("ShaderNodeTexImage"); n.image=img; mt.node_tree.nodes.active=n
sc.render.engine="CYCLES"; sc.cycles.samples=48; sc.world=bpy.data.worlds.new("w"); sc.world.light_settings.distance=14
try:
    p=bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type="CUDA"; p.get_devices()
    for d in p.devices: d.use=d.type=="CUDA"
    sc.cycles.device="GPU"
except Exception as x: print("[gpu]",x)
for i,r in enumerate((br,hr,tr)): r.location.x=300*i
for i,o in enumerate((bo,ho,to)):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active=o; o.data.uv_layers["bake"].active=True
    bpy.ops.object.bake(type="AO",margin=6,use_clear=(i==0),uv_layer="bake")
    o.data.uv_layers["UVMap"].active=True; o.data.uv_layers.remove(o.data.uv_layers["bake"])
img.filepath_raw=OUT+"/ao.png"; img.file_format="PNG"; img.save()
for r in(br,hr,tr): r.location.x=0
bpy.ops.wm.save_as_mainfile(filepath=OUT+"/kit.blend"); print("[done]")
