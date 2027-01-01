import bpy,math,os,bmesh
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
D=os.path.dirname(os.path.abspath(__file__)); bpy.ops.wm.open_mainfile(filepath=D+"/kit.blend")
ob={n:bpy.data.objects[n] for n in("head","body","tail")}
def geo(n,parts,shift=0):
    o=ob[n]; me=o.data; P=list(o["parts"]); k={P.index(p) for p in parts if p in P}; a=me.attributes["part"].data
    return [v.co+Vector((0,-shift,0)) for v in me.vertices],[tuple(p.vertices) for p in me.polygons if a[p.index].value in k]
for lead,sh in(("head",0),("body",40)):
    V,F=geo(lead,["skirt"],sh); A=BVHTree.FromPolygons(V,F)
    for fol in("body","tail"):
        v2,f2=geo(fol,["ball","shoulder","skirt","tail"]); first={}
        for deg in [x*.5 for x in range(0,81)]:
            for d in range(0,360,10):
                if d in first: continue
                ax=Vector((math.cos(math.radians(d)),0,math.sin(math.radians(d)))); R=Matrix.Rotation(math.radians(deg),3,ax)
                if A.overlap(BVHTree.FromPolygons([R@v for v in v2],f2)): first[d]=deg
        print(f"[bend] {lead}>{fol}: first contact {min(first.values()) if first else '>40'} to {max(first.values()) if first else '>40'} deg")
for n in ob:
    for b in ob[n].parent.data.bones:
        if b.name in('Root','Link'): print('[bone]',n,b.name,[round(x,2) for x in b.head_local],'identity' if max(abs(x) for r in (b.matrix_local.to_3x3()-Matrix.Identity(3)) for x in r)<1e-5 else 'ROTATED')
# mouth clearance with the jaws open
o=ob["head"]; r=o.parent; a=bpy.data.actions["open"]; r.animation_data.action=a
if r.animation_data.action_slot is None: r.animation_data.action_slot=a.slots[0]
def clear(f,depth):
    bpy.context.scene.frame_set(f); e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=e.to_mesh(); best=1e9
    for d in m.edges:
        p,q=[m.vertices[i].co.copy() for i in d.vertices]
        if p.y>depth and q.y>depth: continue
        for k in range(21):
            z=p.lerp(q,k/20)
            if z.y<=depth: best=min(best,math.hypot(z.x,z.z))
    return 2*best,min(v.co.y for v in m.vertices),max(math.hypot(v.co.x,v.co.z) for v in m.vertices)
for f in(0,11,22): print("[mouth] frame",f,"clear diameter to 9 units deep, front y, reach radius:",[round(x,1) for x in clear(f,-35)])
