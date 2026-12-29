from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, urllib.request, json
from shapely.geometry import shape
from PIL import Image, ImageDraw
S=DONNEES
X0,Y0,X1,Y1=ZONE
B='https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json&SRSNAME=EPSG:2154'
def get(tn,props):
    out=[];st=0
    while True:
        u=f"{B}&TYPENAMES={tn}&BBOX={X0},{Y0},{X1},{Y1},urn:ogc:def:crs:EPSG::2154&COUNT=5000&STARTINDEX={st}&PROPERTYNAME={props}"
        d=json.load(urllib.request.urlopen(u,timeout=240)); out+=d['features']
        if len(d['features'])<5000: return out
        st+=5000
rte=get('BDTOPO_V3:troncon_de_route','geometrie,nature,position_par_rapport_au_sol,largeur_de_chaussee,nom_collaboratif_gauche,nom_collaboratif_droite,insee_commune_gauche,insee_commune_droite')
print('troncons',len(rte)); print(rte[0]['properties'])
# communes
from noms import communes, commune_de
cn=communes([f['properties'].get('insee_commune_gauche') or '' for f in rte],S+'communes.json')
from config import W2 as W, H2 as H
img=Image.new('I',(W,H),0); dr=ImageDraw.Draw(img); names={};ids=[]
for f in rte:
    p=f['properties']; nm=p.get('nom_collaboratif_gauche') or p.get('nom_collaboratif_droite')
    if not nm or (p.get('nature') or '') in ('Sentier','Escalier','Piste cyclable'): continue
    code=commune_de(p)
    if code is None: continue
    key=(nm,code)
    if key not in names: names[key]=len(names)+1
    i=names[key]; w=(p.get('largeur_de_chaussee') or 5.0)+4
    g=shape(f['geometry'])
    for l in getattr(g,'geoms',[g]):
        b=l.buffer(w/2,cap_style=2)
        for pp in getattr(b,'geoms',[b]): dr.polygon([((x-X0)/2,(Y1-y)/2) for x,y,*_ in pp.exterior.coords],fill=i)
sid=np.array(img,np.int32)
lst=[[n,cn.get(c,c)] for (n,c),i in sorted(names.items(),key=lambda kv:kv[1])]
np.save(S+'street_id.npy',sid); json.dump(lst,open(S+'streets.json','w'),ensure_ascii=False)
print('rues nommees',len(lst),lst[:5])
# axe de toutes les rues et routes, un point tous les 2 m : la page y mesure les longueurs sous l'eau
cel=[];num=[]
for f in rte:
    p=f['properties']; nm=p.get('nom_collaboratif_gauche') or p.get('nom_collaboratif_droite')
    if (p.get('nature') or '') in ('Chemin','Sentier','Escalier','Route empierrée','Piste cyclable') or str(p.get('position_par_rapport_au_sol') or '0')!='0': continue
    i=names.get((nm,commune_de(p)),0) if nm else 0; g=shape(f['geometry'])
    for l in getattr(g,'geoms',[g]):
        n=max(1,round(l.length/2))
        for k in range(n):
            q=l.interpolate((k+.5)/n,normalized=True); c=int((q.x-X0)/2); r=int((Y1-q.y)/2)
            if 0<=c<W and 0<=r<H: cel.append(r*W+c); num.append(i)
np.savez_compressed(S+'axes.npz',cel=np.array(cel,np.int64),num=np.array(num,np.int32)); print('axes km',len(cel)*2/1000)
