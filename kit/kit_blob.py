"""Organic parts: exact-size ellipsoids/capsules -> join -> voxel remesh (union) -> smooth junctions -> QuadriFlow (retries, else decimate).
Faces take the material of the nearest element. seg(p1,p2,r,m) builds a capsule element between two points (limbs)."""
import bpy, math
from mathutils import Vector, Euler
from kit import PARTS
def seg(p1,p2,r,m,w=1.0):
    a,b=Vector(p1),Vector(p2); d=b-a; L=d.length; q=Vector((0,0,1)).rotation_difference(d.normalized()); e=q.to_euler()
    return dict(type='CAPSULE',co=tuple((a+b)/2),r=r,half=L/2,rot=tuple(math.degrees(x) for x in e),m=m,w=w)
def _ellipsoid(co, rad3, rot):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=co)
    o=bpy.context.active_object; o.scale=rad3; o.rotation_euler=[math.radians(a) for a in rot]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True); return o
def _capsule(co, r, half, rot):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=r, location=(0,0,0)); o=bpy.context.active_object
    for v in o.data.vertices: v.co.z += half if v.co.z>0 else -half
    o.rotation_euler=[math.radians(a) for a in rot]; o.location=co
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); return o
def blob(elements, faces=3000, voxel=0.01, smooth=12, smooth_factor=0.5):
    objs=[]
    for e in elements:
        rot=e.get('rot',(0,0,0))
        if e.get('type','ELLIPSOID')=='CAPSULE': objs.append(_capsule(e['co'],e['r'],e['half'],rot))
        else: s=e.get('size',(1,1,1)); objs.append(_ellipsoid(e['co'],(e['r']*s[0],e['r']*s[1],e['r']*s[2]),rot))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.join(); o=bpy.context.active_object
    o.data.remesh_voxel_size=voxel; bpy.ops.object.voxel_remesh()
    sm=o.modifiers.new('sm','SMOOTH'); sm.factor=smooth_factor; sm.iterations=smooth; bpy.ops.object.modifier_apply(modifier=sm.name)
    n0=len(o.data.polygons); base=o.data.copy(); ok=False
    for tgt in (faces,int(faces*0.85),int(faces*1.15)):
        for seed in (0,1,2):
            o.data=base.copy()
            try: bpy.ops.object.quadriflow_remesh(target_faces=tgt, use_mesh_symmetry=False, seed=seed)
            except RuntimeError: continue
            if len(o.data.polygons)<n0*0.5: ok=True; break
        if ok: break
    if not ok:
        o.data=base.copy(); d=o.modifiers.new('d','DECIMATE'); d.ratio=(faces*2)/n0; bpy.ops.object.modifier_apply(modifier=d.name)
    print('BLOB voxel',n0,'->',len(o.data.polygons),'quad' if ok else 'decimated')
    names=[]
    for e in elements:
        if e['m'] not in names: names.append(e['m'])
    o.data.materials.clear()
    for nm in names: o.data.materials.append(bpy.data.materials[nm])
    def metric(p,e):
        q=Euler([math.radians(a) for a in e.get('rot',(0,0,0))]).to_quaternion(); d=q.inverted()@(p-Vector(e['co'])); r=e['r']
        if e.get('type','ELLIPSOID')=='CAPSULE': d.z=max(0,abs(d.z)-e['half']); return d.length/r
        s=e.get('size',(1,1,1)); return Vector((d.x/(s[0]*r),d.y/(s[1]*r),d.z/(s[2]*r))).length
    for poly in o.data.polygons:
        best=min(elements,key=lambda e:metric(o.matrix_world@poly.center,e)*e.get("w",1.0)); poly.material_index=names.index(best['m'])
    PARTS.append(o); return o
