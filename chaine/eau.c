// Ecoulement en surface (Saint-Venant 2D), volumes finis HLL, Chen et Noelle 2017 pour la pente, frottement de Manning semi-implicite.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
#include <immintrin.h>
#define G9 9.81f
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
long simuler(int H,int W,const float*z,const signed char*k,const float*n2,const float*const src[4],float dx,double duree,double cfl,float VM,
 float*h,float*u,float*v,float*hm,float*vm,float*sx,float*sy,double*tfin,long nmax){
 // segments actifs de chaque rang (cellules calculees), et leur reunion avec le rang du dessus pour les faces nord
 typedef struct{int a,b;}Sg; int*s0=calloc(H+2,4),*g0=calloc(H+2,4); Sg*sg=malloc(sizeof(Sg)*(size_t)H*(W/32+2)),*gg=malloc(sizeof(Sg)*(size_t)H*(W/32+2)); int ns=0,ng=0;
 for(int r=0;r<H;r++){ s0[r]=ns;g0[r]=ng;
  for(int p=0;p<2;p++){ int a=-1,d=-1; for(int c=0;c<=W;c++){ int on=c<W&&(k[(long)r*W+c]==1||(p&&r&&k[(long)(r-1)*W+c]==1));
    if(on){if(a<0)a=c;d=c;} if(a>=0&&(c==W||c-d>32)){ if(p)gg[ng++]=(Sg){a,d+1};else sg[ns++]=(Sg){a,d+1}; a=-1;} } } }
 s0[H]=ns;g0[H]=ng;
 int*c0=malloc(4*H),*c1=malloc(4*H); for(int r=0;r<H;r++){c0[r]=W;c1[r]=0;for(int c=0;c<W;c++)if(k[(long)r*W+c]==1){if(c<c0[r])c0[r]=c;c1[r]=c+1;}}
 int S=omp_get_max_threads()*8,R=(H-2+S-1)/S; float*gb=calloc((size_t)4*(S+1)*W,4); double t=*tfin,w=0; long n=0;
 #define ROW(X,r) ((X)+(long)(r)*W)
 #define GF(r,o) for(int y=g0[r];y<g0[(r)+1];y++){int i=gg[y].a;faces(gg[y].b-i,ROW(z,(r)-1)+i,ROW(h,(r)-1)+i,ROW(v,(r)-1)+i,ROW(u,(r)-1)+i,ROW(k,(r)-1)+i,ROW(z,r)+i,ROW(h,r)+i,ROW(v,r)+i,ROW(u,r)+i,ROW(k,r)+i,(o)+i,(o)+W+i,(o)+2*W+i,(o)+3*W+i);}
 for(int r=0;r<H;r++){float mx=0;for(int c=c0[r];c<c1[r];c++){float s=sqrtf(ROW(u,r)[c]*ROW(u,r)[c]+ROW(v,r)[c]*ROW(v,r)[c])+sqrtf(G9*ROW(h,r)[c]);if(s>mx)mx=s;}if(mx>w)w=mx;}
 while(t<duree&&n<nmax){
  float dt=fmin(cfl*dx/fmax(w,1.),.5),q=dt/dx,wm=0; const float*sr=src[(int)fmin(t/900,3)];
  #pragma omp parallel reduction(max:wm)
  { _mm_setcsr(_mm_getcsr()|0x8040); float*f=malloc((size_t)12*W*4),*g1=f+4*W,*g2=f+8*W;
   #pragma omp for schedule(dynamic,1)
   for(int s=0;s<=S;s++){int r=1+s*R;if(r<=H-1){float*o=gb+(size_t)4*s*W;GF(r,o)}}
   #pragma omp for schedule(dynamic,1)
   for(int s=0;s<S;s++){int a=1+s*R,b=a+R<H-1?a+R:H-1;if(a>=b)continue; memcpy(g1,gb+(size_t)4*s*W,(size_t)16*W);
    for(int r=a;r<b;r++){
     if(r==b-1&&b==a+R)memcpy(g2,gb+(size_t)4*(s+1)*W,(size_t)16*W); else {GF(r+1,g2)}
     for(int y=s0[r];y<s0[r+1];y++){ int i=sg[y].a,j=sg[y].b; float*hh=ROW(h,r),*uu=ROW(u,r),*vv=ROW(v,r),*HM=ROW(hm,r),*V=ROW(vm,r),*SX=ROW(sx,r),*SY=ROW(sy,r);const float*zz=ROW(z,r),*nn=ROW(n2,r),*ss=ROW(sr,r);const signed char*kk=ROW(k,r);
      // faces ouest : f[c] = face entre c-1 et c
      faces(j-i+1,zz+i-1,hh+i-1,uu+i-1,vv+i-1,kk+i-1,zz+i,hh+i,uu+i,vv+i,kk+i,f+i,f+W+i,f+2*W+i,f+3*W+i);
      const float*FM=f,*FA=f+W,*FB=f+2*W,*FT=f+3*W,*GM=g1,*GB=g1+2*W,*GT=g1+3*W,*NM=g2,*NA=g2+W,*NT=g2+3*W; float mx=0;
      #pragma omp simd reduction(max:mx)
      for(int c=i;c<j;c++){ int on=kk[c]==1; float h0=hh[c],hn=fmaxf(h0-q*(FM[c+1]-FM[c]+NM[c]-GM[c])+dt*ss[c],0.f); int mo=hn>1e-5f; float hd=fmaxf(hn,1e-5f);
       float x=(h0*uu[c]-q*(FA[c+1]-FB[c]+NT[c]-GT[c]))/hd,y=(h0*vv[c]-q*(FT[c+1]-FT[c]+NA[c]-GB[c]))/hd,s0=sqrtf(x*x+y*y);
       float fr=1.f/(1.f+G9*nn[c]*s0*dt*expf(-1.3333333f*logf(hd))),s1=s0*fr,cap=s1>VM?VM/s1:1.f; fr*=cap;s1*=cap; x=mo?x*fr:0.f;y=mo?y*fr:0.f;s1=mo?s1:0.f;
       hn=on?hn:h0; x=on?x:0.f;y=on?y:0.f; hh[c]=hn;uu[c]=x;vv[c]=y; float cw=(on&mo)?s1+sqrtf(G9*hn):0.f; mx=mx>cw?mx:cw;
       int up=on&(hn>HM[c]); HM[c]=up?hn:HM[c];V[c]=up?s1:V[c];SX[c]=up?x:SX[c];SY[c]=up?y:SY[c]; }
      if(mx>wm)wm=mx; }
     float*tmp=g1;g1=g2;g2=tmp; } }
   free(f); }
  w=wm;t+=dt;n++; }
 free(sg);free(gg);free(s0);free(g0);*tfin=t;free(c0);free(c1);free(gb);return n; }
