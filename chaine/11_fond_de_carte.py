from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, json, io
from scipy import ndimage as ndi
from scipy.cluster.vq import kmeans2
from PIL import Image, ImageDraw
from matplotlib.colors import LightSource
from shapely.geometry import shape
S=DONNEES; OUT=SITE
m=np.load(S+'model.npz'); z=m['z']; H,W=z.shape
X0,Y0,X1,Y1=map(float,open(S+'photo_bbox.txt').read().split())
hs2=LightSource(315,45).hillshade(ndi.gaussian_filter(z.astype(np.float32),2),vert_exag=2.5,dx=2,dy=2)
hs=ndi.zoom(hs2,2,order=1)[:2*H,:2*W]
g=np.round((0.86+0.14*hs)*40)/40
rgb=np.dstack([g*244,g*241,g*233])
bat=np.load(S+'bat1.npy')[:2*H,:2*W]>0; road=np.load(S+'road1.npy')[:2*H,:2*W]
redge=ndi.binary_dilation(road,iterations=1)&~road
rgb[redge]=[208,202,190]; rgb[road]=[255,255,255]
im=Image.fromarray(rgb.clip(0,255).astype(np.uint8)); dr=ImageDraw.Draw(im)
for f in json.load(open(S+'hydro.json'))['features']:
    gg=shape(f['geometry']); bus=str(f['properties'].get('position_par_rapport_au_sol','0'))!='0'
    for l in getattr(gg,'geoms',[gg]):
        pts=[(c[0]-X0,Y1-c[1]) for c in l.coords]
        if len(pts)>1: dr.line(pts,fill=(170,195,220) if bus else (80,135,200),width=2 if bus else 4)
a=np.array(im)
bedge=bat&~ndi.binary_erosion(bat)
a[bat]=[168,166,170]; a[bedge]=[120,118,124]
# commune : ce qui est autour reste visible, mais pâle, et la limite est tracée
from decoupe import OX, OY, WP, HP
import os, shutil
if os.path.exists(S+'commune.json'):
    G=shape(json.load(open(S+'commune.json'))); mk=Image.new('L',(2*W,2*H),0); md=ImageDraw.Draw(mk)
    for p in getattr(G,'geoms',[G]): md.polygon([(x-X0,Y1-y) for x,y,*_ in p.exterior.coords],fill=1)
    hors=np.array(mk)==0
    a[hors]=(a[hors]*0.28+np.array([224,229,229])*0.72).round().astype(np.uint8)
    im=Image.fromarray(a); dr=ImageDraw.Draw(im)
    for p in getattr(G,'geoms',[G]): dr.line([(x-X0,Y1-y) for x,y,*_ in p.exterior.coords],fill=(70,84,104),width=7,joint='curve')
    a=np.array(im)
im=Image.fromarray(a[2*OY:2*(OY+HP),2*OX:2*(OX+WP)])
# vue d'ensemble au pas de 2 m, et tuiles de 1 km au pas de 1 m chargées en zoomant (un seul
# grand plan de plus de 40 millions de pixels ne passe pas sur beaucoup de téléphones)
q=im.resize((WP,HP),Image.Resampling.BOX).quantize(48,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
q.save(OUT+'fond1.png','PNG',optimize=True); print('vue d’ensemble kB',os.path.getsize(OUT+'fond1.png')//1024)
q=im.quantize(32,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
shutil.rmtree(OUT+'fond',ignore_errors=True); os.makedirs(OUT+'fond')
for j in range(0,2*HP,1000):
    for i in range(0,2*WP,1000): q.crop((i,j,min(i+1000,2*WP),min(j+1000,2*HP))).save(OUT+f'fond/{i//1000}_{j//1000}.png',optimize=True)
# étiquettes des rues : 1 à 4 par rue, sur l'axe principal
sid=np.load(S+'street_id.npy'); objs=ndi.find_objects(sid); labs=[]
for k,o in enumerate(objs):
    if o is None: continue
    yy,xx=np.nonzero(sid[o]==k+1); yy=yy+o[0].start; xx=xx+o[1].start; n=len(xx)
    if n<15: continue
    P=np.c_[xx,yy].astype(float); nl=int(np.clip(round(n*4/8/380),1,4))
    if nl>1:
        np.random.seed(0); _,cl=kmeans2(P,nl,minit='++',seed=0)
    else: cl=np.zeros(n,int)
    for c in range(nl):
        Q=P[cl==c]
        if len(Q)<10: continue
        mu=Q.mean(0); i=np.argmin(((Q-mu)**2).sum(1)); cx,cy=Q[i]
        R=Q[((Q-[cx,cy])**2).sum(1)<30**2]
        w,v=np.linalg.eigh(np.cov((R-R.mean(0)).T)); d=v[:,1]; ang=np.degrees(np.arctan2(d[1],d[0]))
        if ang>90: ang-=180
        if ang<=-90: ang+=180
        straight=w[1]/max(w[0],1e-6)
        labs.append([k+1,int(cx)-OX,int(cy)-OY,int(round(ang)),int(n),int(straight>4)])
labs.sort(key=lambda r:-r[4]); json.dump(labs,open(S+'labels.json','w')); print('étiquettes',len(labs))
