"""Repères de l'état des sols pour un poste Météo-France (à recopier dans `sols.reperes` du périmètre).

    python chaine/reperes_sols.py 22 22372001

Même calcul que site/api/sols.js : réservoir de sol de GR4J et évaporation d'Oudin. Les trois
repères sont les réserves (part de la capacité) dépassées 9 fois sur 10, 1 fois sur 2 et 1 fois
sur 10 d'octobre à mars. La capacité de 260 mm vient du bassin de l'Urne (Côtes-d'Armor) ;
ailleurs, elle est à revoir."""
import sys, datetime, numpy as np, pandas as pd
BASE = 'https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/QUOT/'


def etp(T, j, lat):
    lat = np.radians(lat); dr = 1 + .033*np.cos(2*np.pi*j/365); de = .409*np.sin(2*np.pi*j/365 - 1.39)
    ws = np.arccos(-np.tan(lat)*np.tan(de))
    re = 1440/np.pi*.082*dr*(ws*np.sin(lat)*np.sin(de) + np.cos(lat)*np.cos(de)*np.sin(ws))
    return np.where(T > -5, re/2.45*(T + 5)/100, 0)


def reserve(P, E, X=260.):
    s, o = X/2, []
    for p, e in zip(P, E):
        if p >= e: w = np.tanh((p - e)/X); s += X*(1 - (s/X)**2)*w/(1 + s/X*w)
        else: w = np.tanh((e - p)/X); s -= s*(2 - s/X)*w/(1 + (1 - s/X)*w)
        s -= s*(1 - (1 + (4/9*s/X)**4)**-.25); o.append(s/X)
    return np.array(o)


if __name__ == '__main__':
    dep, poste = sys.argv[1:3]; a = datetime.date.today().year
    f = [f'{BASE}Q_{dep}_{n}_RR-T-Vent.csv.gz' for n in (f'previous-1950-{a-2}', f'latest-{a-1}-{a}')]
    d = pd.concat([pd.read_csv(u, sep=';', usecols=['NUM_POSTE', 'LAT', 'LON', 'AAAAMMJJ', 'RR', 'TM', 'TNTXM'], dtype={'NUM_POSTE': str}) for u in f])
    d = d[(d.NUM_POSTE.str.strip() == poste) & (d.AAAAMMJJ >= 19930101)]
    d.index = pd.to_datetime(d.AAAAMMJJ.astype(str)); d = d.reindex(pd.date_range(d.index.min(), d.index.max()))
    lat = d.LAT.dropna().iloc[0]; T = d.TM.fillna(d.TNTXM).interpolate()
    r = pd.Series(reserve(d.RR.fillna(0), etp(T.values, d.index.dayofyear.values, lat)), d.index)
    h = r[str(d.index[0].year + 1):]; h = h[h.index.month.isin([10, 11, 12, 1, 2, 3])]
    print('poste', poste, 'latitude', lat, 'longitude', d.LON.dropna().iloc[0], ':', d.index[0].date(), '->', d.index[-1].date())
    print('"reperes":', h.quantile([.1, .5, .9]).round(3).tolist())
