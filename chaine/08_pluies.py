from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, POSTE_NOM, PREVISION_LAT, PREVISION_LON, CARRES, DEPARTEMENT
import pandas as pd, numpy as np, json, urllib.request
from scipy.stats import gumbel_r
S=DONNEES
dep={'2A':'20','2B':'20'}.get(DEPARTEMENT,DEPARTEMENT)
r=pd.read_pickle(METEO+f'rr1_{dep}.pkl'); s=r[r.NUM_POSTE.astype(str)==POSTE].set_index('t').RR1.sort_index()
s=s[~s.index.duplicated()].asfreq('h')
yrs=s.groupby(s.index.year).count(); good=yrs[yrs>0.85*8760].index
idf={}
for D in [1,3,6,24]:
    m=s.rolling(D,min_periods=D).sum().groupby(s.index.year).max().loc[good]
    loc,sc=gumbel_r.fit(m); idf[D]=[round(loc,3),round(sc,3)]
print(idf)
def paris(t): return (t.tz_localize('UTC').tz_convert('Europe/Paris'))
mois=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
def lab(t): t=paris(t); return f"{t.day} {mois[t.month-1]} {t.year}"
ev=[]
for D,n in [(1,3),(3,2),(24,3)]:
    roll=s.rolling(D,min_periods=D).sum().dropna().sort_values(ascending=False)
    used=[]
    for t,v in roll.items():
        if any(abs((t-u).total_seconds())<5*86400 for u in used): continue
        used.append(t)
        end=t; start=end-pd.Timedelta(hours=D-1)
        a=start-pd.Timedelta(hours=2 if D<24 else 0); b=end+pd.Timedelta(hours=2 if D<24 else 0)
        vals=s.loc[a:b].fillna(0).round(1).tolist()
        ev.append(dict(_t=t,nom=f"{lab(end)} · {v:.1f} mm en {D} h".replace('.',','),d=D,mm=round(float(v),1),h=vals,
                       debut=paris(a-pd.Timedelta(hours=1)).strftime('%H')))
        if len(used)>=n: break
# un même orage peut sortir à plusieurs durées : on n'en garde qu'une fiche (la plus longue), qui cite les autres
grp=[]
for e in ev:
    g=next((g for g in grp if any(abs((e['_t']-x['_t']).total_seconds())<2*86400 for x in g)),None)
    (g.append(e) if g is not None else grp.append([e]))
ev=[]
for g in grp:
    e=dict(max(g,key=lambda x:x['d']))
    e['nom']=e['nom'].split(' · ')[0]+' · '+' · '.join(f"{x['mm']:.1f} mm en {x['d']} h".replace('.',',') for x in sorted(g,key=lambda x:x['d']))
    ev.append(e)
for e in ev: e.pop('_t'); print(e['nom'],len(e['h']),sum(e['h']),max(e['h']))
# prévision Open-Meteo, choix automatique : AROME, ARPEGE, puis modèles plus larges (instantané ; la page la remet à jour à l'ouverture)
# t0 : début de la première heure (secondes), h : pluie de chaque heure, recu : date de réception (ms)
import os,time
u=f"https://api.open-meteo.com/v1/forecast?latitude={PREVISION_LAT}&longitude={PREVISION_LON}&hourly=precipitation&forecast_days=4&timeformat=unixtime&timezone=Europe%2FParis"
try:
    h=json.load(urllib.request.urlopen(u,timeout=60))['hourly']; vals=[]
    for a in h['precipitation']:
        if a is None: break        # valeur manquante : ne veut pas dire « pas de pluie »
        vals.append(a)
    if len(vals)<48: raise ValueError('prévision incomplète')
    prev=dict(t0=h['time'][0]-3600,h=vals,recu=int(time.time()*1000),calcul=None)   # chaque valeur est la pluie de l'heure écoulée
    print('prevision',len(vals),'heures,',round(sum(vals),1),'mm')
except Exception as e:
    old=json.load(open(S+'pluies.json')).get('prev') if os.path.exists(S+'pluies.json') else None
    prev=old if old and 't0' in old else dict(t0=0,h=[],recu=0,calcul=None)
    print('prévision indisponible (',e,') : la page la demandera à l’ouverture')
poste=dict(num=POSTE,nom=POSTE_NOM or str(r[r.NUM_POSTE.astype(str)==POSTE].NOM_USUEL.iloc[0]),annees=[int(good.min()),int(good.max())],n=int(len(good)))
json.dump(dict(idf=idf,evts=ev,prev=prev,poste=poste),open(S+'pluies.json','w'),ensure_ascii=False)
