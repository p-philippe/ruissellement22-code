from config import DONNEES, SITE, METEO, ZONE, RELIEF, POSTE, PREVISION_LAT, PREVISION_LON, CARRES
import numpy as np, urllib.request, time
res=2.0; x0,y0,x1,y1=RELIEF
nx=int((x1-x0)/res); ny=int((y1-y0)/res); dem=np.zeros((ny,nx),np.float32); T=1000
for r in range(0,ny,T):
    for c in range(0,nx,T):
        bx0=x0+c*res; by1=y1-r*res; w=min(T,nx-c); h=min(T,ny-r)
        url=(f"https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&STYLES=&CRS=EPSG:2154"
             f"&BBOX={bx0},{by1-h*res},{bx0+w*res},{by1}&WIDTH={w}&HEIGHT={h}&FORMAT=image/x-bil;bits=32")
        for k in range(4):
            try: b=urllib.request.urlopen(url,timeout=120).read(); break
            except Exception as e: time.sleep(3)
        dem[r:r+h,c:c+w]=np.frombuffer(b,'<f4').reshape(h,w)
dem=np.where(dem<-20,-1,dem)   # pas de relief en mer : l'eau y arrive et disparaît
np.save(DONNEES+'dem2.npy',dem); open(DONNEES+'dem2.txt','w').write(f"{x0} {y1} {res}")
print(dem.shape,np.percentile(dem,[0,1,50,99,100]))
