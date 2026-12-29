"""Page du site : recopie la page, la vue 3D et les icônes du modèle (dossier site/ du dépôt)
dans le dossier du site, et y met le nom du lieu.

La page lit tout le reste (secteurs, poste de pluie, chiffres de la méthode…) dans
donnees.json au chargement : il n'y a rien d'autre à changer à la main.
"""
import os, re, shutil
from config import SITE, MODELE_SITE, NOM

FICHIERS = ['index.html', 'vue3d.js', 'frequentation.js', 'procedure.html', 'documentation.html', 'etude.html', 'etude.pdf', 'licence.html', 'licence.txt', 'licences-tiers.txt', 'favicon.svg', 'favicon.ico', 'favicon-32.png',
            'apple-touch-icon.png', 'icon-192.png', 'icon-512.png', 'site.webmanifest']
memes = os.path.realpath(SITE) == os.path.realpath(MODELE_SITE)
if not memes:
    for f in FICHIERS:
        if os.path.exists(MODELE_SITE + f): shutil.copy(MODELE_SITE + f, SITE + f)
    for d in ('lib', 'doc'): shutil.copytree(MODELE_SITE + d, SITE + d, dirs_exist_ok=True)

# nom du lieu dans le titre, la description et la carte (le reste est lu dans donnees.json)
p = SITE + 'index.html'; s = open(p, encoding='utf-8').read()
s = re.sub(r'<title>[^<]*</title>', f'<title>Ruissellement22 — démonstrateur · {NOM}</title>', s, count=1)
s = re.sub(r'(<meta name="claude:search" content="Simulateur interactif de ruissellement à )[^:]*( :)', rf'\g<1>{NOM}\2', s, count=1)
s = re.sub(r'(aria-label="Carte de )[^:]*( :)', rf'\g<1>{NOM}\2', s, count=1)
# mentions légales : propres à ruissellement22.vercel.app ; une copie a son éditeur et son hébergeur, à indiquer par lui
if not memes: s = re.sub(r' *<p class="note" id="mentions">.*?</p>\n', '', s, count=1)
open(p, 'w', encoding='utf-8').write(s)
print('page prête dans', SITE, '(modèle recopié)' if not memes else '(dossier modèle : titre seul)')
