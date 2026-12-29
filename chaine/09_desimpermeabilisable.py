"""Surfaces qu'on pourrait rendre perméables : part imperméable de chaque cellule des zones bâties,
hors rues et toits, dans le lieu (cours, parkings, places, allées, terrasses)."""
from config import DONNEES as S
import numpy as np
from decoupe import masque
m=np.load(S+'model.npz'); fimp=m['fimp']; urb=m['urb']; isb=m['isb']; H,W=fimp.shape
road=np.load(S+'road1.npy')[:H*2,:W*2].reshape(H,2,W,2).mean((1,3))
ds=np.clip(fimp,0,1)*urb*(1-road)*(~isb)*masque()
print('désimperméabilisable km2 %.2f'%(ds.sum()*4/1e6),'imp urb km2 %.2f'%((fimp*urb).sum()*4/1e6),'dont rues %.2f'%((fimp*urb*road).sum()*4/1e6),'toits %.2f'%((fimp*urb*isb).sum()*4/1e6))
np.save(S+'ds.npy',ds.astype(np.float32))
