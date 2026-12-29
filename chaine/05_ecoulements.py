"""Surface en amont de chaque cellule (m²) : sert à reconnaître les cours d'eau et la zone à calculer."""
from config import DONNEES as S
import numpy as np
from routage import cumul
m=np.load(S+'model.npz'); tot=cumul(m['down'],np.full(m['isb'].shape,4.0)).astype(np.float32)
np.savez_compressed(S+'flow.npz',tot=tot)
print('plus de 1 km² en amont :',int((tot>1e6).sum()),'cellules')
