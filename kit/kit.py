"""Blender (headless, 4.2+) modeling kit for code-built game props.
Every part carries a material NAME; its flat color is only used for the UV layout/ID image (the look comes from the painted texture).
Z-up, meters, front = -Y. finalize(): apply modifiers, join, UV unwrap+pack, normalize to unit height, export OBJ(+UV, usemtl) + mats json."""
import bpy, math, json
from mathutils import Vector, Matrix
PARTS=[]; MATS={}
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name, rgb):
    MATS[name]=rgb
    if name not in bpy.data.materials:
        m=bpy.data.materials.new(name)
        try: m.use_nodes=True
        except Exception: pass
        m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*[c/255 for c in rgb],1)
    return name
def _finish(o, m, bevel=0.0, seg=2, rot=(0,0,0)):
    o.data.materials.clear(); o.data.materials.append(bpy.data.materials[m])
    o.rotation_euler=[math.radians(a) for a in rot]
    if bevel>0:
        b=o.modifiers.new('bev','BEVEL'); b.width=bevel; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=math.radians(40)
    PARTS.append(o); return o
def box(m, size, loc, bevel=0.004, rot=(0,0,0), seg=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.active_object
    o.scale=size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return _finish(o,m,bevel,seg,rot)
def cyl(m, r, h, loc, verts=16, rot=(0,0,0), bevel=0.0, r2=None):
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    else: bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=h, location=loc)
    return _finish(bpy.context.active_object,m,bevel,2,rot)
def sphere(m, r, loc, seg=16, ring=8, scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=r, location=loc); o=bpy.context.active_object
    o.scale=scale; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return _finish(o,m)
def tube(m, pts, r, res=6, sides=10):
    cu=bpy.data.curves.new('c','CURVE'); cu.dimensions='3D'; cu.bevel_depth=r; cu.bevel_resolution=max(1,sides//4); cu.resolution_u=res; cu.use_fill_caps=True
    sp=cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for bp,p in zip(sp.bezier_points,pts): bp.co=p; bp.handle_left_type=bp.handle_right_type='AUTO'
    o=bpy.data.objects.new('tube',cu); bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.convert(target='MESH')
    return _finish(bpy.context.active_object,m)
def from_pydata(m, verts, faces, name='mesh'):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); return _finish(o,m)
def profile(m, pts, depth, loc=(0,0,0), axis='x', bevel=0.0, rot=(0,0,0)):
    """Extrude a closed 2D outline into a solid slab (side silhouettes: car body, rifle, sword blade, chair side).
    pts: [(u,v), ...] counter-clockwise outline in meters. axis='x': outline drawn in the Y-Z plane (u=-Y front..back, v=Z up),
    thickness along X (car body, rifle seen from the side). axis='y': outline in X-Z plane (u=X, v=Z), thickness along Y (front panels).
    axis='z': outline in X-Y plane (u=X, v=Y), thickness along Z (floor plates, table tops with shaped edges). loc = center of the slab."""
    n=len(pts); h=depth/2; V=[]
    for side in (-h,h):
        for (u,v) in pts:
            if axis=='x': V.append((side,u,v))
            elif axis=='y': V.append((u,side,v))
            else: V.append((u,v,side))
    F=[list(range(n))[::-1], list(range(n,2*n))]
    for i in range(n): j=(i+1)%n; F.append([i,j,n+j,n+i])
    me=bpy.data.meshes.new('profile'); me.from_pydata(V,[],F); me.update()
    o=bpy.data.objects.new('profile',me); bpy.context.collection.objects.link(o)
    o.location=loc
    bpy.context.view_layer.objects.active=o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)
    return _finish(o,m,bevel,2,rot)
def lathe(m, pts, loc=(0,0,0), verts=24, axis='z', rot=(0,0,0), bevel=0.0):
    """Revolve a profile around an axis (wheels, tires, bottles, lamps, columns, barrels, cups, knobs).
    pts: [(r,h), ...] radius and height along the axis, from one end to the other (r=0 closes the end)."""
    V=[]; F=[]; n=len(pts)
    for k in range(verts):
        a=2*math.pi*k/verts; c,s_=math.cos(a),math.sin(a)
        for (r,h) in pts:
            if axis=='z': V.append((r*c,r*s_,h))
            elif axis=='x': V.append((h,r*c,r*s_))
            else: V.append((r*c,h,r*s_))
    for k in range(verts):
        k2=(k+1)%verts
        for i in range(n-1): F.append([k*n+i,k2*n+i,k2*n+i+1,k*n+i+1])
    me=bpy.data.meshes.new('lathe'); me.from_pydata(V,[],F); me.update()
    bpy.ops.object.select_all(action='DESELECT')
    o=bpy.data.objects.new('lathe',me); bpy.context.collection.objects.link(o); o.location=loc
    bpy.context.view_layer.objects.active=o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False)
    return _finish(o,m,bevel,2,rot)
def finalize(out_base, uv_margin=0.004):
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS:
        bpy.context.view_layer.objects.active=o; o.select_set(True)
        for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True); o.select_set(False)
    import os
    if os.environ.get('DEBUGPARTS'):
        for o in PARTS:
            bb=[o.matrix_world@Vector(c) for c in o.bound_box]; c=sum(bb,Vector())/8
            print('PART',o.data.materials[0].name if o.data.materials else '-', [round(x,3) for x in c], [round(x,3) for x in o.dimensions])
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active=PARTS[0]; bpy.ops.object.join(); ob=bpy.context.active_object; ob.name='asset'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=uv_margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=uv_margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    bb=[ob.matrix_world@Vector(c) for c in ob.bound_box]; mn=Vector([min(v[i] for v in bb) for i in range(3)]); mx=Vector([max(v[i] for v in bb) for i in range(3)])
    s=1.0/(mx.z-mn.z); off=Vector(((mn.x+mx.x)/2,(mn.y+mx.y)/2,mn.z))
    ob.data.transform(Matrix.Translation(-off)); ob.data.transform(Matrix.Scale(s,4)); ob.data.update()
    bpy.ops.wm.obj_export(filepath=out_base+'.obj', export_selected_objects=False, export_uv=True, export_normals=True, export_materials=True, export_triangulated_mesh=False, forward_axis='NEGATIVE_Z', up_axis='Y', path_mode='STRIP')
    json.dump(MATS, open(out_base+'_mats.json','w'))
    print('FINAL faces',len(ob.data.polygons),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons),'mats',len(MATS))
