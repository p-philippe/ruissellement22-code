from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, json, base64, re, io
from scipy import ndimage as ndi
from PIL import Image
S=DONNEES; OUT=SITE
b64=lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
M=json.load(open(OUT+'donnees.json')); FX=json.load(open(OUT+'flux.json'))
m=np.load(S+'model.npz'); fimp=m['fimp']; urb=m['urb']; isb=m['isb']; H,W=fimp.shape
F=np.load(S+'flow.npz'); tot=F['tot']
from decoupe import masque, vue, cellules_flux, OX, OY, WP, HP
mq=masque(); fc=cellules_flux(tot,isb); assert len(fc)==M['flux']['n']
# noms de rues
from noms import nice
st=json.load(open(S+'streets.json')); sid=np.load(S+'street_id.npy')
names=[[nice(a),b] for a,b in st]
objs=ndi.find_objects(sid)
box=[[o[1].start-OX,o[0].start-OY,o[1].stop-OX,o[0].stop-OY] if o else [0,0,0,0] for o in objs]
box+= [[0,0,0,0]]*(len(names)-len(box))
fs=sid.ravel()[fc].astype(np.uint16)
used=np.unique(fs[fs>0]); print('rues traversées par l eau',len(used),'sur',len(names))
# sites de désimperméabilisation
sites=json.load(open(S+'sites.json'))   # contours BD TOPO déjà en cellules de 2 m (étape 07)
for s in sites:
    s['name']=re.sub(r'\s+',' ',s['name']); s.pop('ref',None)
sd=np.load(S+'site_dep.npy'); sf=np.load(S+'site_flow.npy')
garde=np.load(S+'creux_gardes.npy'); neuf=np.full(int(m['lab'].max())+1,-1); neuf[garde]=np.arange(len(garde))
if len(sd): sd[:,1]=neuf[sd[:,1].astype(int)]; sd=sd[sd[:,1]>=0]
o=np.lexsort((sf[:,1],sf[:,0])); sf=sf[o]
# surfaces totales par groupe (bilan)
c2=np.load(S+'cls1.npy')[:H*2,:W*2].reshape(H,2,W,2); fveg=(c2==0).mean((1,3)); fbare=(c2==1).mean((1,3))
tot6=[float((x*4*mq).sum()) for x in (fimp*urb,fveg*urb,fbare*urb,fimp*~urb,fveg*~urb,fbare*~urb)]
print('surfaces km2',[round(t/1e6,2) for t in tot6],sum(tot6)/1e6)
# couche calculée dans la page : R = part imperméable, G = part transformable hors sites (zones bâties hors rues), B = type de site + 1
from PIL import ImageDraw
road2=np.load(S+'road1.npy')[:H*2,:W*2].reshape(H,2,W,2).mean((1,3))
kim=Image.new('L',(WP,HP),0); kd=ImageDraw.Draw(kim)
for st_ in sites:
    for r in st_['rings']:
        pts=list(zip(r[0::2],r[1::2]))
        if len(pts)>2: kd.polygon(pts,fill=st_['kind']+1)
kk=np.array(kim); kk[vue(ndi.binary_dilation(isb,iterations=1)|~mq)]=0   # comme l'étape 07 : bâtiments et bande de 2 m
srf=np.dstack([vue(np.round(np.clip(fimp,0,1)*255*mq)),vue(np.round(urb*(1-road2)*(~isb)*255*mq)),kk]).astype(np.uint8); srf[vue(isb),0]=0
buf=io.BytesIO(); Image.fromarray(srf,'RGB').save(buf,'PNG',optimize=True); open(OUT+'surfaces.png','wb').write(buf.getvalue()); print('surfaces png kB',len(buf.getvalue())//1024,'cellules de sites',int((kk>0).sum()),'m2 imp sites',float((np.clip(vue(fimp),0,1)*(kk>0)).sum()*4))

P=json.load(open(S+'pluies.json'))
M['fond']=dict(t=500,nx=-(-WP//500),ny=-(-HP//500))
M.update(rues=dict(noms=names,box=box),sites=sites,sdep=b64(sd.astype(np.float32)),sflow=b64(sf.astype(np.float32)),nsflow=len(sf),
         tot6=tot6,pluies=P)
M.pop('retour',None)
# désimperméabilisation générale : cours, parkings, allées hors rues et toits
dsa=np.load(S+'ds_acc.npy').ravel()[fc]; dmax=float(dsa.max())
dq=np.round(np.log1p(dsa)/np.log1p(dmax)*255).astype(np.uint8)
M['ds']=dict(q=b64(dq),amax=dmax,dep=b64(np.load(S+'ds_dep.npy')[garde].astype(np.float32)),tot=float(np.load(S+'ds.npy').sum()*4))
M['rues']['lab']=json.load(open(S+'labels.json'))
print('ds km2',M['ds']['tot']/1e6)
# tout ce que la page affiche de propre au lieu
from config import NOM, SECTEURS, P as PER, PREVISION_LAT, PREVISION_LON
cz=np.load(S+'cls1.npy')[:H*2,:W*2][np.repeat(np.repeat(mq,2,0),2,1)]; part=np.bincount(cz.ravel(),minlength=3)/cz.size
M['lieu']=dict(nom=NOM,commune=PER.get('commune'),avis=bool(PER.get('avis')),aire=int(mq.sum())*4,km2=round(mq.sum()*4/1e6,2),
  secteurs=[dict(nom=sct['nom'],r=M['squares'][f's{i+1}']) for i,sct in enumerate(SECTEURS)],
  prevision=[PREVISION_LAT,PREVISION_LON],poste=P.get('poste'),
  exutoire=PER.get('exutoire'),creux_ignores=PER.get('creux_ignores'),sol=PER.get('sol_aujourdhui'),sols=PER.get('sols',{}).get('poste_nom'),
  part=dict(imp=round(float(part[2]),3),veg=round(float(part[0]),3),nu=round(float(part[1]),3)),
  relief=(lambda p:'LiDAR HD' if p>0.995 else 'LiDAR HD et RGE ALTI' if p>0.005 else 'RGE ALTI')(json.load(open(S+'dem2_source.json'))['lidar']),
  creux=M['nici'],exclus=M['nexcl'],sites=len(sites),sites_m2=round(sum(x['a'] for x in sites)),ds_m2=round(M['ds']['tot']))
print('lieu',{k:v for k,v in M['lieu'].items() if k!='secteurs'})
json.dump(M,open(OUT+'donnees.json','w'),separators=(',',':'),ensure_ascii=False)
json.dump(dict(nom=M['lieu']['nom'],prevision=M['lieu']['prevision'],sols=PER.get('sols'),lecture_commune=PER.get('lecture_commune')),open(OUT+'lieu.json','w'),ensure_ascii=False)   # lu par site/api/
raw=base64.b64decode(FX['b'])+fs.astype('<u2').tobytes()
FX['b']=base64.b64encode(raw).decode(); json.dump(FX,open(OUT+'flux.json','w'))
import os; print({f:os.path.getsize(OUT+f)//1024 for f in os.listdir(OUT)})
