"""Mise en forme des noms de voies de la BD TOPO (« R DES TROIS FRERES » → « Rue des Trois Frères »)."""
import re, unicodedata


def slug(t):
    """« Saint-Brieuc » → « saint-brieuc » (noms de fichiers)."""
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-') or 'lieu'


AB={'R':'Rue','AV':'Avenue','BD':'Boulevard','PL':'Place','IMP':'Impasse','ALL':'Allée','CHE':'Chemin','RTE':'Route','QU':'Quai','QUAI':'Quai',
 'SQ':'Square','RES':'Résidence','LOT':'Lotissement','CRS':'Cours','PROM':'Promenade','VLA':'Villa','HAM':'Hameau','PAS':'Passage','RPT':'Rond-point',
 'ESP':'Esplanade','PARV':'Parvis','VEN':'Venelle','LD':'Lieu-dit','CHEM':'Chemin','VC':'Voie communale','SEN':'Sentier','CTRE':'Centre','ZA':'Zone d’activités',
 'ZI':'Zone industrielle','ZAC':'ZAC','CITE':'Cité','RLE':'Ruelle','TRA':'Traverse','PRV':'Parvis','PONT':'Pont','MTE':'Montée','CAR':'Carrefour','GR':'Grande rue','DOM':'Domaine'}
small={'DE','DU','DES','LA','LE','LES','ET','AU','AUX','EN','SUR','SOUS'}
ACC={'FRERES':'Frères','EGLISE':'Église','GENERAL':'Général','MARECHAL':'Maréchal','ECOLE':'École','ECOLES':'Écoles','PRE':'Pré','PRES':'Prés','LEON':'Léon','LEO':'Léo','THEATRE':'Théâtre','GARE':'Gare','CHATEAU':'Château','HOPITAL':'Hôpital','ETANG':'Étang','PERE':'Père','REPUBLIQUE':'République','LIBERATION':'Libération','EMILE':'Émile','ETIENNE':'Étienne','EUGENE':'Eugène','HELENE':'Hélène','JOSEPHINE':'Joséphine','MAIRIE':'Mairie','SEVIGNE':'Sévigné','CLEMENCEAU':'Clemenceau','ALLEE':'Allée','ALLEES':'Allées','CITE':'Cité','RESIDENCE':'Résidence','CHENES':'Chênes','HETRES':'Hêtres','ERABLES':'Érables','PRAIRIE':'Prairie','VALLEE':'Vallée','FONTAINE':'Fontaine','COTE':'Côte','COTES':'Côtes','GENETS':'Genêts','ILE':'Île','REMY':'Rémy','RENE':'René','ANDRE':'André','HERVE':'Hervé','GUEGUEN':'Guéguen','GOUEDIC':'Gouëdic','GOUET':'Gouët','LEGUE':'Légué','PLERIN':'Plérin','PLEDRAN':'Plédran','PLOUFRAGAN':'Ploufragan','TREGUEUX':'Trégueux','LANGUEUX':'Langueux','PENTHIEVRE':'Penthièvre','RABELAIS':'Rabelais','FRANCAIS':'Français','FREGATES':'Frégates','FREDERIC':'Frédéric','BENOIT':'Benoît','JEROME':'Jérôme','GREGOIRE':'Grégoire','MEDECIN':'Médecin','ELISABETH':'Élisabeth','ECLUSE':'Écluse','PECHEURS':'Pêcheurs','MERE':'Mère','EVEQUE':'Évêque','EVECHE':'Évêché','CATHEDRALE':'Cathédrale','HOTEL':'Hôtel','HOTELLERIE':'Hôtellerie','RIVIERE':'Rivière','BRUYERES':'Bruyères','GENERALE':'Générale','PARE':'Paré','MENDES':'Mendès','BIENVENUE':'Bienvenüe'}
def cap(x):
    return '-'.join(ACC.get(p, p.capitalize()) for p in x.split('-'))
def nice(n):
    if n!=n.upper(): return n
    w=n.split(); out=[]
    for i,x in enumerate(w):
        if i==0 and x in AB: out.append(AB[x]); continue
        if x.startswith("L'") or x.startswith("D'"): out.append(x[:2].lower()+cap(x[2:])); continue
        out.append(x.lower() if x in small and i>0 else cap(x))
    return ' '.join(out)


def communes(codes, cache=None):
    """Noms des communes à partir de leurs codes INSEE (geo.api.gouv.fr), gardés dans un fichier."""
    import json, os, urllib.request
    noms = json.load(open(cache)) if cache and os.path.exists(cache) else {}
    for c in sorted(set(codes) - set(noms) - {''}):
        try:
            noms[c] = json.load(urllib.request.urlopen(f'https://geo.api.gouv.fr/communes/{c}?fields=nom', timeout=60))['nom']
        except Exception:
            try:
                r = json.load(urllib.request.urlopen(f'https://geo.api.gouv.fr/communes?code={c}&type=arrondissement-municipal&fields=nom', timeout=60))
                noms[c] = r[0]['nom'] if r else c
            except Exception: noms[c] = c
    if cache: json.dump(noms, open(cache, 'w'), ensure_ascii=False)
    return noms


def commune_de(p):
    """Code INSEE d'un tronçon de rue ; None s'il est hors de la commune du périmètre."""
    from config import COMMUNE
    g, d = p.get('insee_commune_gauche') or '', p.get('insee_commune_droite') or ''
    if not COMMUNE: return g
    return COMMUNE if COMMUNE in (g, d) else None
