from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, json, base64, io
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
from matplotlib.colors import LightSource
from shapely.geometry import shape
S=DONNEES
OUT=SITE
import os; os.makedirs(OUT,exist_ok=True)
b64=lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
m=np.load(S+'model.npz'); lab=m['lab']; zb=m['zb']; filled=m['filled']; outdep=m['outdep']; areas=m['areas']
batmax=m['batmax']; z=m['z']; H,W=lab.shape; nd=int(lab.max())
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
idx=np.arange(1,nd+1)
dd=filled-zb
dmax=ndi.maximum(dd,lab,idx); zmin=ndi.minimum(zb,lab,idx); spill=ndi.maximum(filled,lab,idx)
LIM=2.5
excl=dmax>LIM   # remblais sans ouvrage connu, carrière : l'eau est supposée passer
print('exclues',excl.sum(),'volume',int((ndi.sum(dd,lab,idx)*4)[excl].sum()))
# courbes hauteur-volume : 40 paliers
K=40
L=lab.ravel(); zr=zb.ravel()
cells=np.flatnonzero((L>0)); cells=cells[~excl[L[cells]-1]]
kk=L[cells]-1; hrel=zr[cells]-zmin[kk]
order=np.argsort(kk,kind='stable'); cells,kk,hrel=cells[order],kk[order],hrel[order]
top=spill-zmin
lev=np.linspace(0,1,K+1)[None,:]*top[:,None]
V=np.zeros((nd,K+1))
st=np.searchsorted(kk,np.arange(nd)); en=np.searchsorted(kk,np.arange(nd),side='right')
for k in range(nd):
    if excl[k] or en[k]==st[k]: continue
    h=hrel[st[k]:en[k]]
    V[k]=np.maximum(lev[k][:,None]-h[None,:],0).sum(1)*4
Vmax=np.where(excl,0,V[:,-1])
# ordre amont -> aval
od=np.where(outdep[1:]>0,outdep[1:],0)
indeg=np.bincount(od[od>0]-1,minlength=nd)
q=list(np.flatnonzero(indeg==0)); topo=[]
while q:
    k=q.pop(); topo.append(k); o=od[k]
    if o>0:
        indeg[o-1]-=1
        if indeg[o-1]==0: q.append(o-1)
rest=[k for k in np.argsort(-spill) if indeg[k]>0]; print('ordre',len(topo),'sur',nd,'reste (boucles)',len(rest)); topo+=rest
# creux gardés dans la page : ceux qui touchent la commune et tous ceux dont l'eau peut y déborder
from decoupe import masque, vue, indice, cellules_flux, OX, OY, WP, HP
mq=masque(); ici=np.zeros(nd,bool); t=np.unique(lab[mq]); ici[t[t>0]-1]=True
garde=ici.copy()
for k in reversed(topo):
    if od[k]>0 and garde[od[k]-1]: garde[k]=True
g_=np.flatnonzero(garde); neuf=np.zeros(nd+1,np.int64); neuf[g_+1]=np.arange(1,len(g_)+1)
np.save(S+'creux_gardes.npy',g_); print('creux',nd,'dans la commune',int(ici.sum()),'gardés',len(g_))
# secteurs tests
def sq(x0,x1,y0,y1): return (int((Y1-y1)/2),int((Y1-y0)/2),int((x0-X0)/2),int((x1-X0)/2))
SQ={k:sq(*v) for k,v in CARRES.items()}
sec=np.zeros((H,W),np.uint8)
for i,(a,b,c,d) in enumerate(SQ.values()): sec[a:b,c:d]=i+1
# bâtiments au contact d'une cellule de cuvette
bm=batmax
near=ndi.maximum_filter(bm,size=3)   # id de bâtiment voisin (approx : le plus grand id)
nb_=int(bm.max())+1; dedans=np.bincount(bm[mq],minlength=nb_)*2>=np.bincount(bm.ravel(),minlength=nb_); dedans[0]=False
near=np.where(dedans[near],near,0)   # bâtiments de la commune seulement
usage=json.load(open(S+'bat_usage.json'))
bc=near.ravel()[cells]
okb=bc>0
pairs={}
for c,k,h,b in zip(cells[okb],kk[okb],hrel[okb],bc[okb]):
    pairs.setdefault((int(k),int(b)),[]).append((h,int(c)))
# il faut au moins 5 cellules (20 m²) en eau contre le mur : on garde la 3e plus basse
pairs={kb:sorted(v)[4] for kb,v in pairs.items() if len(v)>=5}
# eau qui coule : cellules drainant 800 m² à 1 km²
F=np.load(S+'flow.npz'); facc=F['acc']; ftot=F['tot']
fcell=cellules_flux(ftot,m['isb'])
zs=ndi.gaussian_filter(z,3); gy,gx=np.gradient(zs,2); Sl=np.clip(np.hypot(gx,gy),0.005,0.3)
nman=np.where(m['fimp']>0.5,0.016,0.05)
kc=np.round(np.log((nman/np.sqrt(Sl)).ravel()[fcell]/0.02)/np.log(50)*255).clip(0,255).astype(np.uint8)
road=np.load(S+'road1.npy'); rd=road[:H*2,:W*2].reshape(H,2,W,2).mean((1,3))>0.25
flags=(m['urb'].ravel()[fcell].astype(np.uint8)|(rd.ravel()[fcell].astype(np.uint8)<<1)|(sec.ravel()[fcell]<<2)).astype(np.uint8)
fb=near.ravel()[fcell]
AMAX=1.2e6
qa=np.round(np.log1p(facc.reshape(5,-1)[:,fcell])/np.log1p(AMAX)*255).clip(0,255).astype(np.uint8)
bids=sorted({b for _,b in pairs}|set(np.unique(fb[fb>0]).tolist())); bmap={b:i for i,b in enumerate(bids)}
fbi=np.array([bmap[b]+1 if b>0 else 0 for b in fb],np.uint16)
fmask=np.zeros(H*W,bool); fmask[fcell]=True
raw=fbi.astype('<u2').tobytes()+qa.tobytes()+kc.tobytes()+flags.tobytes()+np.packbits(vue(fmask.reshape(H,W)).ravel()).tobytes()+np.packbits(vue(m['isb']).ravel()).tobytes()
open(OUT+'flux.json','w').write(json.dumps({'b':base64.b64encode(raw).decode()}))
print('cellules d ecoulement',len(fcell))
pk=np.array([[k,bmap[b],round(hc[0]*100),hc[1]%W-OX,hc[1]//W-OY] for (k,b),hc in pairs.items() if garde[k]],np.int32)
pk[:,0]=neuf[pk[:,0]+1]-1
pk=pk[np.argsort(pk[:,0])]
cy=ndi.center_of_mass(np.ones_like(bm),bm,bids) if bids else []
bsec=[int(sec[int(r),int(c)]) for r,c in cy]
bhab=[1 if usage[b] in ('Résidentiel','Indifférencié') else 0 for b in bids]
print('batiments au contact',len(bids),'paires',len(pk))
# (le fond de carte est produit par 11_fond_de_carte.py)
# cellules : position, cuvette, hauteur au-dessus du fond
ok=mq.ravel()[cells]; cells,kk,hrel=cells[ok],neuf[kk[ok]+1]-1,hrel[ok]
top,V,Vmax,areas,excl_=top[g_],V[g_],Vmax[g_],areas[g_],excl[g_]; od=neuf[od[g_]]
topo=[int(neuf[k+1]-1) for k in topo if garde[k]]
meta=dict(W=WP,H=HP,nd=len(g_),nici=int(ici.sum()),nexcl=int((excl&ici).sum()),K=K,
  cells=dict(n=int(len(cells)),i=b64(indice(cells).astype(np.uint32)),k=b64(kk.astype(np.uint16)),h=b64(np.round(hrel*100).astype(np.uint16)),
             s=b64(sec.ravel()[cells])),
  top=b64(top.astype(np.float32)),V=b64(V.astype(np.float32)),Vmax=b64(Vmax.astype(np.float32)),
  out=b64(od.astype(np.int32)),topo=b64(np.array(topo,np.int32)),areas=b64(areas.astype(np.float32)),
  excl=b64(excl_.astype(np.uint8)),
  bat=dict(n=len(bids),pairs=b64(pk.astype(np.int32)),sec=bsec,hab=bhab,ids=[int(b) for b in bids]),
  squares={k:[c-OX,a-OY,d-c,b-a] for k,(a,b,c,d) in SQ.items()},
  x0=X0+OX*2,y1=Y1-OY*2,res=2,flux=dict(n=int(len(fcell)),amax=AMAX))
s=json.dumps(meta,separators=(',',':')); open(OUT+'donnees.json','w').write(s)
print('json kB',len(s)//1024,'cells',len(cells))
