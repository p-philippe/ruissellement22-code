from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as _np
if not hasattr(_np,"in1d"): _np.in1d=_np.isin
import numpy as np, json
from scipy import ndimage as ndi
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
from affine import Affine
S=DONNEES
m=np.load(S+'model.npz'); zb=m['zb']; z=m['z']; urb=m['urb']; fimp=m['fimp']; isb=m['isb']; batmax=m['batmax']
H,W=zb.shape
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
cls1=np.load(S+'cls1.npy'); c2=cls1[:H*2,:W*2].reshape(H,2,W,2)
fveg=(c2==0).mean((1,3)); fbare=(c2==1).mean((1,3))
aff=Affine(2,0,X0,0,-2,Y1); vf=ViewFinder(affine=aff,shape=zb.shape,nodata=np.nan); g=Grid(viewfinder=vf)
# relief avec cours d'eau creusés : on reprend zb (déjà creusé) 
filled=np.array(g.fill_depressions(g.fill_pits(Raster(zb,viewfinder=vf))))
infl=g.resolve_flats(Raster(filled,viewfinder=vf))
fd=g.flowdir(infl)
A=4.0
groups=[fimp*urb,fimp*~urb,fveg*urb+fbare*urb,fveg*~urb,fbare*~urb]
acc=[]
for w in groups:
    a=np.array(g.accumulation(fd,weights=Raster((w*A).astype(np.float64),viewfinder=vf)))
    acc.append(a.astype(np.float32))
tot=np.array(g.accumulation(fd)).astype(np.float32)*A
np.savez_compressed(S+'flow.npz',acc=np.stack(acc),tot=tot,fd=np.array(fd).astype(np.int16),filled=filled.astype(np.float32))
for t in [500,1000,2000,5000]: print(t,(tot>=t).sum())
