"""Fit painted sheet to UV islands: resize to mask size, overwrite ERODE px of each island border with interior color (no white seams),
write <prefix>_tex.png and a tangent normal map from luminance <prefix>_nrm.png"""
import sys, os, numpy as np
from PIL import Image
from scipy import ndimage
pre,paint=sys.argv[1],sys.argv[2]
m=np.asarray(Image.open(pre+'_mask.png'))>127; S=m.shape[0]
p=np.asarray(Image.open(paint).convert('RGB').resize((S,S),Image.LANCZOS)).astype(np.float32)
inner=ndimage.binary_erosion(m,iterations=int(os.environ.get("ERODE","2")))
_,(iy,ix)=ndimage.distance_transform_edt(~inner,return_indices=True)
tex=p[iy,ix]; tex[inner]=p[inner]
Image.fromarray(tex.astype(np.uint8)).save(pre+'_tex.png')
h=ndimage.gaussian_filter(tex.mean(2)/255,1.2); s=3.0
gx=ndimage.sobel(h,1)*s; gy=-ndimage.sobel(h,0)*s
n=np.dstack([-gx,-gy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True)
Image.fromarray(((n*0.5+0.5)*255).astype(np.uint8)).save(pre+'_nrm.png'); print('APPLIED',pre)
