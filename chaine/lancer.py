"""Fait tout le site d'un lieu, d'un seul coup.

    python chaine/lancer.py --commune "Morlaix" --taille 2
    python chaine/lancer.py perimetres/morlaix.json          # périmètre déjà écrit
    python chaine/lancer.py perimetres/morlaix.json --depuis 8   # reprendre à l'étape 08

Les options --commune, --adresse, --gps, --zone, --taille, --nom… sont celles de
chaine/perimetre.py. Le site est écrit dans sites/<lieu>/ : il suffit de publier ce
dossier (voir docs/procedure.md).
"""
import os, subprocess, sys, time

ICI = os.path.dirname(os.path.abspath(__file__)); RACINE = os.path.dirname(ICI)
args = sys.argv[1:]
depuis = 0
if '--depuis' in args:
    i = args.index('--depuis'); depuis = int(args[i + 1]); del args[i:i + 2]
if args and args[0].endswith('.json'):
    fichier = os.path.abspath(args[0])
else:
    out = subprocess.run([sys.executable, os.path.join(ICI, 'perimetre.py')] + args, check=True, capture_output=True, text=True).stdout
    print(out.strip()); fichier = out.strip().splitlines()[-1]
env = dict(os.environ, RUISS_PERIMETRE=fichier)
etapes = sorted(f for f in os.listdir(ICI) if f[:2].isdigit() and f.endswith('.py'))
t0 = time.time()
for e in etapes:
    if int(e[:2]) < depuis: continue
    t = time.time(); print(f'\n=== {e}', flush=True)
    r = subprocess.run([sys.executable, os.path.join(ICI, e)], env=env, cwd=RACINE)
    if r.returncode:
        raise SystemExit(f'\nL’étape {e} a échoué. Corrigez puis reprenez avec : '
                         f'python chaine/lancer.py {os.path.relpath(fichier, RACINE)} --depuis {int(e[:2])}')
    print(f'    ({time.time() - t:.0f} s)')
sys.path.insert(0, ICI); os.environ['RUISS_PERIMETRE'] = fichier
from config import SITE  # noqa: E402
print(f'\nTerminé en {(time.time() - t0) / 60:.0f} min. Site prêt dans {os.path.relpath(SITE, RACINE)}/')
print(f'Pour le voir : python -m http.server -d {os.path.relpath(SITE, RACINE)} 8000, puis http://localhost:8000')
