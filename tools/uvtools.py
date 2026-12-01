"""UV layout (material-ID fill, no outlines) + edge guide (convex edges = ivory, concave edges = charcoal) + island mask.
Usage: uvtools.py model.obj outprefix [size]   env SOFT=<px> softens per-face material borders (organic)"""
import sys, os, json, numpy as np
from PIL import Image, ImageDraw
obj,pre=sys.argv[1],sys.argv[2]; S=int(sys.argv[3]) if len(sys.argv)>3 else 2048
mats=json.load(open(obj[:-4]+'_mats.json'))
V=[];T=[];F=[];cur=None
for l in open(obj):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('vt '): T.append([float(x) for x in l.split()[1:3]])
    elif l.startswith('usemtl'): cur=l.split()[1]
    elif l.startswith('f '):
        p=[x.split('/') for x in l.split()[1:]]; F.append(([int(a[0])-1 for a in p],[int(a[1])-1 for a in p],cur))
V=np.array(V); T=np.array(T)
uvpx=lambda ti:[(T[t][0]*(S-1),(1-T[t][1])*(S-1)) for t in ti]
def fnorm(vi):
    P=V[vi]; n=np.zeros(3)
    for k in range(len(P)): n+=np.cross(P[k],P[(k+1)%len(P)])
    return n/(np.linalg.norm(n)+1e-12)
N=[fnorm(f[0]) for f in F]; C=[V[f[0]].mean(0) for f in F]
lay=Image.new('RGB',(S,S),(255,255,255)); dl=ImageDraw.Draw(lay)
gui=Image.new('RGB',(S,S),(24,24,24)); dg=ImageDraw.Draw(gui)
mask=Image.new('L',(S,S),0); dm=ImageDraw.Draw(mask)
for vi,ti,m in F:
    poly=uvpx(ti); dl.polygon(poly,fill=tuple(mats.get(m,(200,200,200)))); dg.polygon(poly,fill=(110,110,110)); dm.polygon(poly,fill=255)
E={}
for fi,(vi,ti,m) in enumerate(F):
    for k in range(len(vi)):
        a,b=vi[k],vi[(k+1)%len(vi)]; E.setdefault((min(a,b),max(a,b)),[]).append((fi,ti[k],ti[(k+1)%len(vi)]))
W=max(4,S//300); nconv=ncon=0
for (a,b),lst in E.items():
    if len(lst)==2:
        (f1,_,_),(f2,_,_)=lst; ang=np.degrees(np.arccos(np.clip(np.dot(N[f1],N[f2]),-1,1)))
        if ang<25: continue
        convex=np.dot(N[f1],C[f2]-C[f1])<0
    else: convex=True
    col=(255,246,222) if convex else (58,58,62); nconv+=convex; ncon+=not convex
    for fi,t1,t2 in lst: dg.line(uvpx([t1,t2]),fill=col,width=W)
if os.environ.get('SOFT'):
    from scipy import ndimage as nd
    sg=float(os.environ['SOFT']); Mk=(np.asarray(mask)>127).astype(np.float32); L=np.asarray(lay,np.float32)
    num=np.stack([nd.gaussian_filter(L[...,c]*Mk,sg) for c in range(3)],-1); den=nd.gaussian_filter(Mk,sg)[...,None]
    lay=Image.fromarray(np.clip(np.where(Mk[...,None]>0,num/np.maximum(den,1e-4),255),0,255).astype(np.uint8))
lay.save(pre+'_layout.png'); gui.save(pre+'_edges.png'); mask.save(pre+'_mask.png')
print('UV',pre,'faces',len(F),'convex',nconv,'concave',ncon,'coverage %.1f%%'%(100*np.asarray(mask).mean()/255))
