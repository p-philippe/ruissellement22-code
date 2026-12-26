from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, json
from routage import cumul
S=DONNEES
m=np.load(S+'model.npz'); zb=m['zb']; z=m['z']; urb=m['urb']; fimp=m['fimp']; isb=m['isb']; batmax=m['batmax']
H,W=zb.shape
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
cls1=np.load(S+'cls1.npy'); c2=cls1[:H*2,:W*2].reshape(H,2,W,2)
fveg=(c2==0).mean((1,3)); fbare=(c2==1).mean((1,3))
down=m['down']; fd=m['fd']; filled=m['filled']   # chemins de l'eau calculés à l'étape 04
A=4.0
groups=[fimp*urb,fimp*~urb,fveg*urb+fbare*urb,fveg*~urb,fbare*~urb]
acc=[cumul(down,w*A).astype(np.float32) for w in groups]
tot=cumul(down,np.full((H,W),A)).astype(np.float32)
np.savez_compressed(S+'flow.npz',acc=np.stack(acc),tot=tot,fd=fd,filled=filled.astype(np.float32))
for t in [500,1000,2000,5000]: print(t,(tot>=t).sum())
