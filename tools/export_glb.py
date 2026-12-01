"""OBJ(+UV) + painted texture + normal map -> GLB. Corner normals smoothed across edges < 35 deg (hard edges stay hard)."""
import sys, numpy as np, trimesh
from PIL import Image
from collections import defaultdict
obj,tex,nrm,out=sys.argv[1:5]
V=[];T=[];F=[]
for l in open(obj):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('vt '): T.append([float(x) for x in l.split()[1:3]])
    elif l.startswith('f '):
        p=[x.split('/') for x in l.split()[1:]]; vi=[int(a[0])-1 for a in p]; ti=[int(a[1])-1 for a in p]
        for k in range(1,len(p)-1): F.append((vi[0],vi[k],vi[k+1],ti[0],ti[k],ti[k+1]))
V=np.array(V); T=np.array(T); F=np.array(F); fv=F[:,:3]
fn=np.cross(V[fv[:,1]]-V[fv[:,0]],V[fv[:,2]]-V[fv[:,0]]); fa=np.linalg.norm(fn,axis=1); fn/=(fa[:,None]+1e-12)
adj=defaultdict(list)
for i,f in enumerate(fv):
    for v in f: adj[v].append(i)
cos=np.cos(np.radians(35)); CN=np.zeros((len(F),3,3))
for i,f in enumerate(fv):
    for c,v in enumerate(f):
        nb=adj[v]; w=(fn[nb]@fn[i])>cos; n=(fn[nb][w]*fa[nb][w,None]).sum(0); CN[i,c]=n/(np.linalg.norm(n)+1e-12)
P=V[fv].reshape(-1,3); UV=T[F[:,3:]].reshape(-1,2); N=CN.reshape(-1,3)
m=trimesh.Trimesh(P,np.arange(len(P)).reshape(-1,3),vertex_normals=N,process=False)
mat=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.open(tex).convert('RGB'),normalTexture=Image.open(nrm).convert('RGB'),metallicFactor=0.0,roughnessFactor=0.8)
m.visual=trimesh.visual.TextureVisuals(uv=UV,material=mat); m.export(out,include_normals=True); print('GLB',out,'tris',len(F))
