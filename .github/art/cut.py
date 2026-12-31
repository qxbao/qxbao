"""Cut the figures of a sheet out of its green ground and split them. 

Usage: python cut.py <sheet.png> <output folder> name1,name2   (names from left to right; needs numpy and scipy)
Then run size.py on the output folder.
"""
import sys,numpy as np
from PIL import Image
from scipy import ndimage as nd
sheet,out,names=sys.argv[1],sys.argv[2],sys.argv[3].split(',')
a=np.asarray(Image.open(sheet).convert('RGB')).astype(float)
r,g,b=a[...,0],a[...,1],a[...,2]; ex=g-np.maximum(r,b)
al=1-np.clip((ex-60)/(150-60),0,1)
lim=np.maximum(r,b)+ 20
edge=nd.binary_dilation(al<.5,iterations=5)
g2=np.where(edge&(g>lim),np.maximum(r,b),g)
m=al>.5; m=nd.binary_opening(m,iterations=2)
lab,n=nd.label(nd.binary_dilation(m,iterations=9)); size=nd.sum(m,lab,range(1,n+1))
big=sorted(np.argsort(size)[::-1][:len(names)]+1,key=lambda i:nd.center_of_mass(lab==i)[1])
for i,nm in zip(big,names):
    ys,xs=np.where((lab==i)&m); y0,y1,x0,x1=ys.min()-3,ys.max()+4,xs.min()-3,xs.max()+4; y0=max(y0,0);x0=max(x0,0)
    A=np.where(lab==i,al,0)[y0:y1,x0:x1]
    im=np.dstack([r,g2,b])[y0:y1,x0:x1]
    Image.fromarray(np.dstack([im,A*255]).round().clip(0,255).astype('uint8'),'RGBA').save(f'{out}/{nm}.png'); print(nm,x1-x0,y1-y0,(x0,y0))
