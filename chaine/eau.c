// Ecoulement en surface (Saint-Venant 2D), volumes finis HLL, Chen et Noelle 2017 pour la pente, frottement de Manning semi-implicite.
#include <math.h>
#include <sys/mman.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
#include <immintrin.h>
#define G9 9.81f
static inline float inv43(float h){ union{float f;unsigned i;}a={h}; a.i=a.i/3+709921077u; float y=a.f; y=y*(2.f/3)+h/(3*y*y); y=y*(2.f/3)+h/(3*y*y); return 1.f/(h*y); }   // h^(-4/3), a 1e-4 pres
// un rang de faces entre les cellules (z1,h1,n1:normale,t1:transverse,k1) et (z2,...). sorties: masse, elan gauche, elan droit, transverse
static inline void faces(int n,const float*restrict z1,const float*restrict h1,const float*restrict u1,const float*restrict t1,const signed char*restrict k1,
 const float*restrict z2,const float*restrict h2,const float*restrict u2,const float*restrict t2,const signed char*restrict k2,
 float*restrict M,float*restrict A,float*restrict B,float*restrict T){
 #pragma omp simd
 for(int c=0;c<n;c++){
  float H1=h1[c],H2=h2[c],a=z1[c],b=z2[c],ul=u1[c],ur=u2[c]; int m1=k1[c]==0,m2=k2[c]==0;
  float zz=fminf(fmaxf(a,b),fminf(a+H1,b+H2)),hl=fmaxf(fminf(a+H1-zz,H1),0.f),hr=fmaxf(fminf(b+H2-zz,H2),0.f);
  float cl=sqrtf(G9*hl),cr=sqrtf(G9*hr); int wl=hl>1e-6f,wr=hr>1e-6f;
  float s1=fminf(ul-cl,ur-cr),s2=fmaxf(ul+cl,ur+cr);
  float sl=wl?(wr?s1:ul-cl):ur-2*cr, sr=wr?(wl?s2:ur+cr):ul+2*cl; sl=fminf(sl,0.f);sr=fmaxf(sr,0.f);
  float ql=hl*ul,qr=hr*ur,fl=ql*ul+.5f*G9*hl*hl,fr=qr*ur+.5f*G9*hr*hr,i=1.f/fmaxf(sr-sl,1e-6f);
  float m=(sr*ql-sl*qr+sl*sr*(hr-hl))*i,p=(sr*fl-sl*fr+sl*sr*(qr-ql))*i; int sec=!(wl|wr); m=sec?0.f:m;p=sec?0.f:p;
  float t=m*(m>0?t1[c]:t2[c]),pa=p+.5f*G9*(H1+hl)*(zz-a),pb=p+.5f*G9*(H2+hr)*(zz-b),pw=.5f*G9*(m1?H2*H2:H1*H1); int mur=m1|m2;
  M[c]=mur?0.f:m;A[c]=mur?pw:pa;B[c]=mur?pw:pb;T[c]=mur?0.f:t; }
}
// La carte est decoupee en tuiles de TH x TW cellules. Chaque tuile avance a son propre pas de temps (DT / 2^niveau), selon l'eau la plus
// rapide chez elle et ses voisines ; une tuile seche est sautee. Les echanges entre tuiles sont cumules des deux cotes : aucune eau perdue.
#define TH 32
#define TW 64
#define NMAX 9
typedef struct{float v[2][3][TH>TW?TH:TW];}Bord;   // cumul (flux x temps) : [cote amont, cote aval][masse, elan normal, transverse]
#define DEC(n) float n[TH*TW],n##_[80];   // decalage : evite que les tableaux se genent dans le cache
typedef struct{DEC(z)DEC(h)DEC(u)DEC(v)DEC(n2)DEC(hm)float src[4][TH*TW+80];signed char k[TH*TW];}__attribute__((aligned(64))) Tuile;
long simuler(int H,int W,const float*z,const signed char*k0,const float*n2,const float*const src[4],float dx,double duree,double cfl,float VM,
 float*h,float*u,float*v,float*hm,double*tfin,long nmax){
 #define ROW(X,r) ((X)+(long)(r)*W)
 int ny=(H+TH-1)/TH,nx=(W+TW-1)/TW,N=ny*nx; size_t to=(sizeof(Tuile)*(size_t)N+(2<<20)-1)>>21<<21; Tuile*tu=aligned_alloc(2<<20,to); madvise(tu,to,MADV_HUGEPAGE);
 Bord*bo=calloc(N,sizeof(Bord)),*bn=calloc(N,sizeof(Bord)); float*w=calloc(N,4); unsigned char*util=calloc(N,1),*eau=calloc(N,1),*pl=calloc((size_t)4*N,1),*act=calloc(N,1),*niv=calloc(N,1);
 float*const CH[4]={h,u,v,hm}; const size_t O_[4]={offsetof(Tuile,h),offsetof(Tuile,u),offsetof(Tuile,v),offsetof(Tuile,hm)};
 #pragma omp parallel for schedule(dynamic,8)
 for(int i=0;i<N;i++){ int y0=i/nx*TH,x0=i%nx*TW,y1=y0+TH<H?y0+TH:H,x1=x0+TW<W?x0+TW:W,m=x1-x0; float mw=0; Tuile*T=tu+i; memset(T,0,sizeof*T);
  for(int r=y0;r<y1;r++){ int p=(r-y0)*TW; memcpy(T->z+p,ROW(z,r)+x0,4*m);memcpy(T->n2+p,ROW(n2,r)+x0,4*m);memcpy(T->k+p,ROW(k0,r)+x0,m); for(int q=0;q<4;q++)memcpy(T->src[q]+p,ROW(src[q],r)+x0,4*m);
   for(int g=0;g<4;g++)memcpy((float*)((char*)T+O_[g])+p,ROW(CH[g],r)+x0,4*m);
   for(int c=0;c<m;c++){ int o=p+c; if((r==0||r==H-1||x0+c==0||x0+c==W-1)&&T->k[o]==1)T->k[o]=2;   // le tour de la carte n'est pas calcule
    if(T->k[o]==1){util[i]=1;for(int q=0;q<4;q++)if(T->src[q][o]>0)pl[(size_t)q*N+i]=1;}
    if(T->h[o]>0&&T->k[o]){eau[i]=1;float s=sqrtf(T->u[o]*T->u[o]+T->v[o]*T->v[o])+sqrtf(G9*T->h[o]);if(s>mw)mw=s;} } }
  w[i]=mw; }
 double t=*tfin; long n=0; int*lb=malloc(8*N),*lt=malloc(4*N);
 while(t<duree-1e-9&&n<nmax){
  int qt=(int)fmin((t+1e-6)/900,3); double DT=fmin(.5,duree-t); if(qt<3)DT=fmin(DT,(qt+1)*900.-t); int L=0;
  #define VOIS(i,f) {int y_=(i)/nx,x_=(i)%nx; if(x_){int j=(i)-1;f} if(x_<nx-1){int j=(i)+1;f} if(y_){int j=(i)-nx;f} if(y_<ny-1){int j=(i)+nx;f}}
  for(int i=0;i<N;i++){ int a=eau[i]||pl[(size_t)qt*N+i]; float m=w[i]; VOIS(i,{a|=eau[j]||pl[(size_t)qt*N+j];if(w[j]>m)m=w[j];}) act[i]=a&&util[i];
   int l=0; while(l<NMAX&&DT/(1<<l)>cfl*dx/fmax(1.05*m,1e-3))l++; niv[i]=l; if(act[i]&&l>L)L=l; }
  for(int s=0;s<(1<<L);s++){ int nb=0,nt=0;
   #define DU(l,s) ((s)%(1<<(L-(l)))==0)
   #define MX(a,b) ((a)>(b)?(a):(b))
   #define MN(a) ((a)>L?L:(a))
   for(int i=0;i<N;i++){ int x=i%nx,l=MN(niv[i]);
    if(x&&(act[i]||act[i-1])&&(eau[i]|eau[i-1])&&DU(MX(l,MN(niv[i-1])),s))lb[nb++]=2*i;
    if(i>=nx&&(act[i]||act[i-nx])&&(eau[i]|eau[i-nx])&&DU(MX(l,MN(niv[i-nx])),s))lb[nb++]=2*i+1;
    if(act[i]&&DU(l,s+1))lt[nt++]=i; }
   #pragma omp parallel
   { _mm_setcsr(_mm_getcsr()|0x8040);
    #pragma omp for schedule(dynamic,16)
    for(int e=0;e<nb;e++){ int i=lb[e]>>1,nord=lb[e]&1,j=nord?i-nx:i-1,l=MX(MN(niv[i]),MN(niv[j])); float d=DT/(1<<l),M[TW+TH],A[TW+TH],B[TW+TH],T[TW+TH];
     Bord*b=(nord?bn:bo)+i; const Tuile*P=tu+j,*Q=tu+i; int m;
     if(nord){ m=TW; int o=(TH-1)*TW; faces(TW,P->z+o,P->h+o,P->v+o,P->u+o,P->k+o,Q->z,Q->h,Q->v,Q->u,Q->k,M,A,B,T); }
     else { m=TH; float g[8][TH]; signed char kk[2][TH];
      for(int r=0;r<TH;r++){ int o=r*TW,p=o+TW-1; g[0][r]=P->z[p];g[1][r]=P->h[p];g[2][r]=P->u[p];g[3][r]=P->v[p];kk[0][r]=P->k[p];g[4][r]=Q->z[o];g[5][r]=Q->h[o];g[6][r]=Q->u[o];g[7][r]=Q->v[o];kk[1][r]=Q->k[o]; }
      faces(TH,g[0],g[1],g[2],g[3],kk[0],g[4],g[5],g[6],g[7],kk[1],M,A,B,T); }
     #pragma omp simd
     for(int c=0;c<m;c++){ b->v[0][0][c]+=d*M[c];b->v[0][1][c]+=d*A[c];b->v[0][2][c]+=d*T[c]; b->v[1][0][c]+=d*M[c];b->v[1][1][c]+=d*B[c];b->v[1][2][c]+=d*T[c]; } }
    #pragma omp for schedule(dynamic,4)
    for(int e=0;e<nt;e++){ int i=lt[e]; enum{m=TW}; Tuile*T=tu+i; const float*z=T->z; float*h=T->h,*u=T->u,*v=T->v; const signed char*k=T->k; float dt=DT/(1<<MN(niv[i])),q=dt/dx,iv=1.f/dt,mw=0; int mouille=0;
     float f[4][TW+1],g[8][TW],*g1=g[0],*g2=g[4]; Bord*O=bo+i,*Nd=bn+i,*E=i%nx<nx-1?bo+i+1:0,*Sd=i+nx<N?bn+i+nx:0;
     #define GR(X,a) ((X)+(a)*TW)
     for(int c=0;c<m;c++){GR(g1,0)[c]=Nd->v[1][0][c]*iv;GR(g1,2)[c]=Nd->v[1][1][c]*iv;GR(g1,3)[c]=Nd->v[1][2][c]*iv;}
     for(int y=0;y<TH;y++){ int p=y*TW;
      if(y<TH-1)faces(m,z+p,h+p,v+p,u+p,k+p,z+p+TW,h+p+TW,v+p+TW,u+p+TW,k+p+TW,GR(g2,0),GR(g2,1),GR(g2,2),GR(g2,3));
      else for(int c=0;c<m;c++){GR(g2,0)[c]=Sd?Sd->v[0][0][c]*iv:0;GR(g2,1)[c]=Sd?Sd->v[0][1][c]*iv:0;GR(g2,3)[c]=Sd?Sd->v[0][2][c]*iv:0;}
      // la derniere face lue deborde d'une case : sans suite, elle est remplacee juste apres (64 faces d'un coup, bien plus rapide que 63)
      faces(m,z+p,h+p,u+p,v+p,k+p,z+p+1,h+p+1,u+p+1,v+p+1,k+p+1,f[0]+1,f[1]+1,f[2]+1,f[3]+1);
      f[0][0]=O->v[1][0][y]*iv;f[2][0]=O->v[1][1][y]*iv;f[3][0]=O->v[1][2][y]*iv; f[0][m]=E?E->v[0][0][y]*iv:0;f[1][m]=E?E->v[0][1][y]*iv:0;f[3][m]=E?E->v[0][2][y]*iv:0;
      float*restrict hh=h+p,*restrict uu=u+p,*restrict vv=v+p,*restrict HM=T->hm+p; const float*nn=T->n2+p,*ss=T->src[qt]+p; const signed char*kk=k+p;
      const float*FM=f[0],*FA=f[1],*FB=f[2],*FT=f[3],*GM=GR(g1,0),*GB=GR(g1,2),*GT=GR(g1,3),*NM=GR(g2,0),*NA=GR(g2,1),*NT=GR(g2,3); float mx=0,mh=0;
      #pragma omp simd reduction(max:mx,mh)
      for(int c=0;c<m;c++){ int on=kk[c]==1; float h0=hh[c],hn=fmaxf(h0-q*(FM[c+1]-FM[c]+NM[c]-GM[c])+dt*ss[c],0.f); int mo=hn>1e-5f; float hd=fmaxf(hn,1e-5f);
       float x=(h0*uu[c]-q*(FA[c+1]-FB[c]+NT[c]-GT[c]))/hd,y=(h0*vv[c]-q*(FT[c+1]-FT[c]+NA[c]-GB[c]))/hd,s0=sqrtf(x*x+y*y);
       float fr=1.f/(1.f+G9*nn[c]*s0*dt*inv43(hd)),s1=s0*fr,cap=s1>VM?VM/s1:1.f; fr*=cap;s1*=cap; x=mo?x*fr:0.f;y=mo?y*fr:0.f;s1=mo?s1:0.f;
       hn=on?hn:h0; x=on?x:0.f;y=on?y:0.f; hh[c]=hn;uu[c]=x;vv[c]=y; float cw=(on&mo)?s1+sqrtf(G9*hn):0.f; mx=mx>cw?mx:cw; float hk=kk[c]?hn:0.f; mh=mh>hk?mh:hk;
       int up=on&(hn>HM[c]); HM[c]=up?hn:HM[c]; }
      if(mx>mw)mw=mx;
      if(mh>0)mouille=1;
      float*tmp=g1;g1=g2;g2=tmp; }
     w[i]=mw;eau[i]=mouille; memset(O->v[1],0,sizeof O->v[1]);memset(Nd->v[1],0,sizeof Nd->v[1]); if(E)memset(E->v[0],0,sizeof E->v[0]); if(Sd)memset(Sd->v[0],0,sizeof Sd->v[0]); }
   } }
  t+=DT;n++; }
 #pragma omp parallel for schedule(dynamic,8)
 for(int i=0;i<N;i++){ int y0=i/nx*TH,x0=i%nx*TW,y1=y0+TH<H?y0+TH:H,m=x0+TW<W?TW:W-x0; for(int r=y0;r<y1;r++)for(int g=0;g<4;g++)memcpy(ROW(CH[g],r)+x0,(float*)((char*)(tu+i)+O_[g])+(r-y0)*TW,4*m); }
 *tfin=t; free(tu);free(bo);free(bn);free(w);free(util);free(eau);free(pl);free(act);free(niv);free(lb);free(lt); return n; }
