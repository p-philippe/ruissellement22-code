from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as _np
if not hasattr(_np,"in1d"): _np.in1d=_np.isin
import numpy as np, json, re
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
from pysheds.grid import Grid
from pysheds.sview import Raster, ViewFinder
from affine import Affine
S=DONNEES
# Sites à désimperméabiliser, lus dans la BD TOPO (IGN) comme le reste de la chaîne :
#   0 cours d'école  : zones d'activité « Enseignement primaire » (écoles maternelles et élémentaires)
#   1 parkings       : équipements de transport « Parking »
#   2 places, parvis : zones d'activité « Espace public »
# On garde les contours dont le centre est dans la zone ; la surface retenue est la part
# imperméable vue sur les photos, hors bâtiments et hors d'une bande de 2 m autour d'eux
# (débords de toit, murs, contours de bâtiments un peu décalés). Les parcs et squares,
# surtout verts, ne sont pas retenus ; les parkings et places sans contour connu non plus.
import urllib.request, time
from shapely.geometry import shape
from noms import nice
B=('https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json'
   '&SRSNAME=EPSG:2154&BBOX={},{},{},{},urn:ogc:def:crs:EPSG::2154&COUNT=5000'.format(*ZONE))
def get(tn):
    out=[];st=0
    while True:
        for k in range(5):
            try: d=json.load(urllib.request.urlopen(B+f'&TYPENAMES={tn}&STARTINDEX={st}',timeout=240)); break
            except Exception as e: print('nouvel essai',tn,e); time.sleep(5+10*k)
        else: raise SystemExit('BD TOPO injoignable : '+tn)
        out+=d['features']
        if len(d['features'])<5000: return out
        st+=5000
cand=[]
for f in get('BDTOPO_V3:zone_d_activite_ou_d_interet'):
    p=f['properties']
    if p.get('nature')=='Enseignement primaire': cand.append((0,f))
    elif p.get('nature')=='Espace public' and p.get('nature_detaillee') in ('Place','Esplanade','Parvis'): cand.append((2,f))
for f in get('BDTOPO_V3:equipement_de_transport'):
    if f['properties'].get('nature')=='Parking': cand.append((1,f))
print('contours BD TOPO',len(cand))
m=np.load(S+'model.npz'); fimp=m['fimp']; urb=m['urb']; isb=m['isb']; first=m['first']
F=np.load(S+'flow.npz'); fd=F['fd']; tot=F['tot']
H,W=fimp.shape; X0,_,X1,Y1=ZONE
from decoupe import masque, cellules_flux, OX, OY
mq=masque(); fidx=-np.ones(H*W,np.int64); fc=cellules_flux(tot,isb); fidx[fc]=np.arange(len(fc))
vf=ViewFinder(affine=Affine(2,0,X0,0,-2,Y1),shape=(H,W),nodata=0); g=Grid(viewfinder=vf)
fdr=Raster(fd.astype(np.int64),viewfinder=vf)
sites=[];dep=[];flo=[]
bat2=ndi.binary_dilation(isb,iterations=1)
st_names=json.load(open(S+'streets.json')); sid=np.load(S+'street_id.npy')
for kind,f in sorted(cand,key=lambda t:(t[0],t[1]['properties']['cleabs'])):
    p=f['properties']; geo=shape(f['geometry'])
    # l'IGN met un carré de 5 m × 5 m quand il ne connaît pas le contour : on l'écarte
    if geo.is_empty or geo.area<100: continue
    c=geo.centroid
    if not(X0<c.x<X1 and ZONE[1]<c.y<Y1) or not mq[int((Y1-c.y)/2),int((c.x-X0)/2)]: continue
    polys=list(geo.geoms) if geo.geom_type=='MultiPolygon' else [geo]
    rings=[]
    for pg in polys:
        pg=pg.simplify(0.3)
        for r in [pg.exterior]+list(pg.interiors):
            rings.append([v for x,y,*_ in r.coords for v in (round((x-X0)/2-OX,1),round((Y1-y)/2-OY,1))])
    im=Image.new('L',(W,H),0); dr=ImageDraw.Draw(im)
    for pg in polys:
        dr.polygon([((x-X0)/2,(Y1-y)/2) for x,y,*_ in pg.exterior.coords],fill=1)
        for r in pg.interiors: dr.polygon([((x-X0)/2,(Y1-y)/2) for x,y,*_ in r.coords],fill=0)
    ins=np.array(im)>0
    ins&=~bat2&mq
    w=np.where(ins&~isb,fimp,0)*4.0
    A=w.sum()
    if A<20: continue
    k=len(sites)
    rr,cc=np.nonzero(ins)
    name=re.sub(r'\s+',' ',(p.get('toponyme') or '').strip())
    if name.lower() in ('parking','école','place',''):
        # sans nom propre : « Parking · secteur » + la voie nommée la plus proche (à 150 m au plus)
        r0,r1,c0,c1=max(0,rr.min()-75),min(H,rr.max()+76),max(0,cc.min()-75),min(W,cc.max()+76)
        sv=sid[r0:r1,c0:c1]; dd=ndi.distance_transform_edt(~ins[r0:r1,c0:c1])
        rue=nice(st_names[sv[sv>0][dd[sv>0].argmin()]-1][0]) if (sv>0).any() else ''
        name=['École','Parking','Place'][kind]+(' · secteur '+rue if rue else '')
    sites.append(dict(name=name,kind=kind,a=round(float(A)),ign=round(geo.area),x=int(cc.mean())-OX,y=int(rr.mean())-OY,
                      box=[int(cc.min())-OX,int(rr.min())-OY,int(cc.max())-OX,int(rr.max())-OY],ref=p['cleabs'],rings=rings))
    # creux recevant l'eau du site
    fl=first[w>0]; wu=w[w>0]*urb[w>0]; wn=w[w>0]*(~urb[w>0])
    for d in np.unique(fl[fl>0]):
        mm=fl==d; dep.append((k,int(d)-1,float(wu[mm].sum()),float(wn[mm].sum())))
    # chemins d'écoulement en aval
    for part,wt in ((0,w*urb),(1,w*~urb)):
        if wt.sum()<1: continue
        a=np.array(g.accumulation(fdr,weights=Raster(wt.astype(np.float64),viewfinder=vf)))
        nz=np.flatnonzero((a.ravel()>0.5)&(fidx>=0))
        for c,v in zip(fidx[nz],a.ravel()[nz]): flo.append((k,int(c),part,float(v)))
print('sites',len(sites),'surface',sum(s['a'] for s in sites),'IGN',sum(s['ign'] or 0 for s in sites))
print('liens creux',len(dep),'liens ecoulement',len(flo))
json.dump(sites,open(S+'sites.json','w'),ensure_ascii=False)
np.save(S+'site_dep.npy',np.array(dep,np.float64)); np.save(S+'site_flow.npy',np.array(flo,np.float64))
