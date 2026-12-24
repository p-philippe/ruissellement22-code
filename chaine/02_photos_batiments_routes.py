from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, urllib.request, io, time, json
from PIL import Image
from shapely.geometry import shape
from PIL import ImageDraw
from scipy import ndimage as ndi
S=DONNEES
X0,Y0,X1,Y1=ZONE
res=1.0; W=int((X1-X0)/res); H=int((Y1-Y0)/res)
def wms(layer,bx0,by0,bx1,by1,w,h):
    u=(f"https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS={layer}&STYLES=&CRS=EPSG:2154"
       f"&BBOX={bx0},{by0},{bx1},{by1}&WIDTH={w}&HEIGHT={h}&FORMAT=image/png")
    for k in range(5):
        try: return np.array(Image.open(io.BytesIO(urllib.request.urlopen(u,timeout=180).read())).convert('RGB'))
        except Exception as e: time.sleep(4)
    raise RuntimeError(u)
cls=np.zeros((H,W),np.uint8); T=1400
def tuile(rc):
    r,c=rc; w=min(T,W-c); h=min(T,H-r); bx0=X0+c*res; by1=Y1-r*res; by0=by1-h*res; bx1=bx0+w*res
    rgb=wms('ORTHOIMAGERY.ORTHOPHOTOS',bx0,by0,bx1,by1,w,h).astype(np.float32); irc=wms('ORTHOIMAGERY.ORTHOPHOTOS.IRC',bx0,by0,bx1,by1,w,h).astype(np.float32)
    nd=(irc[...,0]-irc[...,1])/(irc[...,0]+irc[...,1]+1e-6)
    mx=rgb.max(-1); mn=rgb.min(-1); sat=(mx-mn)/(mx+1e-6); yel=(rgb[...,0]+rgb[...,1])/2-rgb[...,2]
    nd=ndi.uniform_filter(nd,3); sat=ndi.uniform_filter(sat,3); yel=ndi.uniform_filter(yel,3)
    k=np.full(nd.shape,2,np.uint8); veg=nd>-0.1; k[veg]=0; k[(~veg)&(sat>=0.10)&(yel>=10)]=1
    cls[r:r+h,c:c+w]=k
from concurrent.futures import ThreadPoolExecutor
tu=[(r,c) for r in range(0,H,T) for c in range(0,W,T)]
with ThreadPoolExecutor(6) as ex:      # six tuiles à la fois : l'attente du réseau domine
    for i,_ in enumerate(ex.map(tuile,tu),1):
        if i%8==0 or i==len(tu): print('photos',i,'/',len(tu),flush=True)
# bâtiments et routes BD TOPO
B='https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json&SRSNAME=EPSG:2154'
def get(tn,props):
    out=[];st=0
    while True:
        u=f"{B}&TYPENAMES={tn}&BBOX={X0},{Y0},{X1},{Y1},urn:ogc:def:crs:EPSG::2154&COUNT=5000&STARTINDEX={st}&PROPERTYNAME={props}"
        d=json.load(urllib.request.urlopen(u,timeout=240)); out+=d['features']
        if len(d['features'])<5000: return out
        st+=5000
bat=get('BDTOPO_V3:batiment','geometrie,usage_1'); rte=get('BDTOPO_V3:troncon_de_route','geometrie,nature,largeur_de_chaussee')
print('batiments',len(bat),'routes',len(rte))
img=Image.new('I',(W,H),0); dr=ImageDraw.Draw(img); usage=['']
for i,f in enumerate(bat,1):
    g=shape(f['geometry']); usage.append(f['properties'].get('usage_1') or '')
    for p in getattr(g,'geoms',[g]): dr.polygon([(x-X0,Y1-y) for x,y,*_ in p.exterior.coords],fill=i)
batid=np.array(img,np.int32)
ri=Image.new('L',(W,H),0); d2=ImageDraw.Draw(ri)
for f in rte:
    p=f['properties']; n=p.get('nature') or ''
    if n in ('Chemin','Sentier','Escalier','Route empierrée','Piste cyclable'): continue
    w=p.get('largeur_de_chaussee') or 4.0; g=shape(f['geometry'])
    for l in getattr(g,'geoms',[g]):
        b=l.buffer(w/2,cap_style=2)
        for pp in getattr(b,'geoms',[b]): d2.polygon([(x-X0,Y1-y) for x,y,*_ in pp.exterior.coords],fill=1)
road=np.array(ri)>0
# règle de forme : grands aplats « imperméables » loin du bâti et des routes = champs clairs
near=ndi.binary_dilation((batid>0)|road,iterations=15)
lab,n=ndi.label(cls==2); sz=ndi.sum(np.ones_like(lab),lab,np.arange(1,n+1)); fr=ndi.mean(near,lab,np.arange(1,n+1))
far=np.zeros(n+1,bool); far[1:]=(sz>2000)&(fr<0.3); cls[far[lab]]=1
cls[(batid>0)|road]=2
np.save(S+'cls1.npy',cls); np.save(S+'bat1.npy',batid); json.dump(usage,open(S+'bat_usage.json','w')); np.save(S+'road1.npy',road)
open(S+'photo_bbox.txt','w').write(f"{X0} {Y0} {X1} {Y1}")
print('veg %.1f sol nu %.1f imp %.1f'%tuple(np.bincount(cls.ravel(),minlength=3)/cls.size*100))
