from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as _np
if not hasattr(_np,"in1d"): _np.in1d=_np.isin
import numpy as np
from scipy import ndimage as ndi
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
from affine import Affine
S=DONNEES
m=np.load(S+'model.npz'); fimp=m['fimp']; urb=m['urb']; isb=m['isb']; lab=m['lab']; H,W=fimp.shape
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
road=np.load(S+'road1.npy')[:H*2,:W*2].reshape(H,2,W,2).mean((1,3))
from decoupe import masque
ds=np.clip(fimp,0,1)*urb*(1-road)*(~isb)*masque()
print('désimperméabilisable km2 %.2f'%(ds.sum()*4/1e6),'imp urb km2 %.2f'%((fimp*urb).sum()*4/1e6),'dont rues %.2f'%((fimp*urb*road).sum()*4/1e6),'toits %.2f'%((fimp*urb*isb).sum()*4/1e6))
F=np.load(S+'flow.npz'); fd=F['fd'].astype(np.int64)
aff=Affine(2,0,X0,0,-2,Y1); vf=ViewFinder(affine=aff,shape=(H,W),nodata=0); g=Grid(viewfinder=vf)
acc=np.array(g.accumulation(Raster(fd,viewfinder=vf),weights=Raster((ds*4).astype(np.float64),viewfinder=vf))).astype(np.float32)
# vérif : même calcul pour le groupe imp·urb doit redonner F['acc'][0]
chk=np.array(g.accumulation(Raster(fd,viewfinder=vf),weights=Raster((fimp*urb*4).astype(np.float64),viewfinder=vf))).astype(np.float32)
print('écart contrôle',float(np.abs(chk-F['acc'][0]).max()),float(F['acc'][0].max()))
nd=int(lab.max()); dep=ndi.sum(ds*4,lab,np.arange(1,nd+1)).astype(np.float32)
np.save(S+'ds_acc.npy',acc); np.save(S+'ds_dep.npy',dep); np.save(S+'ds.npy',ds.astype(np.float32))
