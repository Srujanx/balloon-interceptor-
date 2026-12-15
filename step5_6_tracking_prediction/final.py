from evalpred import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
PQ,PR=0.3,0.03
# ---- tracks for every toss (physics KF), save ----
out={}; ntr=0
for k in sorted(A.files):
    rows=[]
    for si,(t,p) in enumerate(SEGS[k]):
        w=W(k[:3],p); kf=BalloonKF(PQ,PR,PHYS)
        for i in range(len(t)):
            x=kf.update(t[i],w[i]); rows.append([t[i],si]+list(w[i])+list(x)+[kf.cov_trace()])
    out[k]=np.array(rows).reshape(-1,12); ntr+=len(rows)>0
np.savez_compressed('tracks_all.npz',**out)
print('tosses with tracks:',ntr,'of',len(A.files))
# ---- plots: 3 test tosses ----
tests=[k for k in sorted(A.files) if SPLIT.get(k)=='test'][:3]
fig,ax=plt.subplots(1,3,figsize=(15,4))
for a_,k in zip(ax,tests):
    d=out[k]
    a_.plot(d[:,0],d[:,3],'.',color='0.7',ms=3,label='raw height')
    for si in np.unique(d[:,1]):
        m=d[:,1]==si; a_.plot(d[m,0],d[m,6],'-',lw=1.5)
    a_.set_title(k+' (test): height above camera'); a_.set_xlabel('s'); a_.set_ylabel('m'); a_.grid()
ax[0].legend(); plt.tight_layout(); plt.savefig('tracks_3_test.png',dpi=80)
