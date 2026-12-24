from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as _np
if not hasattr(_np,"in1d"): _np.in1d=_np.isin
import numpy as np, json
from scipy import ndimage as ndi
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
from affine import Affine
from shapely.geometry import shape
S=DONNEES
dem=np.load(S+'dem2.npy'); DX0,DY1,res=map(float,open(S+'dem2.txt').read().split())
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
r0=int((DY1-Y1)/2); c0=int((X0-DX0)/2); H=int((Y1-Y0)/2); W=int((X1-X0)/2)
z=dem[r0:r0+H,c0:c0+W].astype(float).copy(); z0=z.copy()
# 1. cours d'eau (y compris busés) creusés selon un profil toujours descendant
hy=json.load(open(S+'hydro.json'))['features']; nburn=0
for f in hy:
    g=shape(f['geometry'])
    for l in getattr(g,'geoms',[g]):
        n=max(int(l.length/1.0),2); pts=[l.interpolate(i/n,normalized=True) for i in range(n+1)]
        rc=[(int((Y1-p.y)/2),int((p.x-X0)/2)) for p in pts]; rc=[(a,b) for a,b in rc if 0<=a<H and 0<=b<W]
        if len(rc)<3: continue
        e=np.array([z[a,b] for a,b in rc])
        fw=np.minimum.accumulate(e); bw=np.minimum.accumulate(e[::-1])[::-1]
        prof=fw if fw[-1]<=bw[0] else bw
        for (a,b),v in zip(rc,prof): z[a,b]=min(z[a,b],v-0.3)
        nburn+=1
print('troncons creuses',nburn)
# 2. bâtiments : obstacles (+1 m : au-delà, l eau passe par portes et porches)
bat1=np.load(S+'bat1.npy'); cls1=np.load(S+'cls1.npy')
b2=bat1[:H*2,:W*2].reshape(H,2,W,2); batmax=b2.max((1,3)); isb=batmax>0
zb=z+np.where(isb,1.0,0.0)
c2=cls1[:H*2,:W*2].reshape(H,2,W,2)
fimp=(c2==2).mean((1,3)); fveg=(c2==0).mean((1,3)); fbare=(c2==1).mean((1,3))
urb=ndi.uniform_filter(fimp,51)>0.25
# 3. remplissage des cuvettes
aff=Affine(2,0,X0,0,-2,Y1); vf=ViewFinder(affine=aff,shape=z.shape,nodata=np.nan); g=Grid(viewfinder=vf)
filled=np.array(g.fill_depressions(g.fill_pits(Raster(zb,viewfinder=vf))))
infl=g.resolve_flats(Raster(filled,viewfinder=vf)); fd=np.array(g.flowdir(infl))
dd=filled-zb; dep=dd>0.02
lab,n=ndi.label(dep,np.ones((3,3)))
idx=np.arange(1,n+1)
vmax=ndi.sum(dd,lab,idx)*4; dmax=ndi.maximum(dd,lab,idx)
keep=(vmax>=3)&(dmax>=0.15)
remap=np.zeros(n+1,np.int64); remap[1:][keep]=np.arange(1,keep.sum()+1); lab=remap[lab]; nd=int(keep.sum())
print('cuvettes gardees',nd,'sur',n,'volume total m3 %.0f'%vmax[keep].sum())
# 4. aval de chaque cellule
dirs={64:(-1,0),128:(-1,1),1:(0,1),2:(1,1),4:(1,0),8:(1,-1),16:(0,-1),32:(-1,-1)}
rr,cc=np.indices(z.shape); down=-np.ones(z.size,np.int64)
for k,(dy,dx) in dirs.items():
    m=fd==k; a,b=rr[m]+dy,cc[m]+dx; ok=(a>=0)&(a<H)&(b>=0)&(b<W); down[(rr[m]*W+cc[m])[ok]]=(a*W+b)[ok]
L=lab.ravel()
first=np.where(L>0,L,0).astype(np.int64); nxt=down.copy(); undec=(first==0)&(nxt>=0)
for it in range(40):
    i=np.flatnonzero(undec)
    if len(i)==0: break
    t=nxt[i]; f2=first[t]
    hit=f2>0; first[i[hit]]=f2[hit]; undec[i[hit]]=False
    dead=(~hit)&(nxt[t]<0)&(~undec[t]); undec[i[dead]]=False
    nxt[i[~hit]]=nxt[t[~hit]]; undec[i[(nxt[i]<0)]]=False
print('iterations',it)
# 5. exutoire et cuvette aval
outdep=np.full(nd+1,-1,np.int64); spill=np.zeros(nd+1)
cells=np.flatnonzero(L>0); dl=down[cells]; out=(dl<0)|(L[np.maximum(dl,0)]!=L[cells])
for c,d in zip(cells[out],dl[out]):
    k=L[c]
    if outdep[k]==-1: outdep[k]=first[d] if d>=0 else 0
spill[1:]=ndi.maximum(filled,lab,np.arange(1,nd+1))
# 6. surfaces contributrices directes par classe et zone urbaine
fl=first.reshape(z.shape); A=4.0
def s(w): return ndi.sum(w*A,fl,np.arange(1,nd+1))
areas=np.stack([s(fimp*urb),s(fveg*urb),s(fbare*urb),s(fimp*~urb),s(fveg*~urb),s(fbare*~urb)],1)
np.savez_compressed(S+'model.npz',z=z0,zb=zb,lab=lab,filled=filled,outdep=outdep,spill=spill,areas=areas,fimp=fimp,isb=isb,batmax=batmax,urb=urb,first=fl)
print('surface rattachee a une cuvette km2 %.2f'%(areas.sum()/1e6),'domaine km2',z.size*4/1e6)
