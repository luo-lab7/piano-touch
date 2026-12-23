"""Operations on previously localized silent frame sequences. Optional dependencies."""
import numpy as np
import cv2
from scipy.optimize import isotonic_regression
from scipy.ndimage import gaussian_filter1d
def pool(m,h=16,w=8):
    return cv2.resize(m.reshape(-1,m.shape[-1]),(w,h*len(m)),interpolation=cv2.INTER_AREA).astype('float64').reshape(len(m),-1)
def patches(clip):
    # Three bands: key face including reflections, front including fingers, and neighborhood.
    return (pool(clip[:,10:106,29:43]),pool(clip[:,78:144,23:49]),pool(clip[:,16:144,0:72]))
def delta(x):
    return np.sqrt(np.mean(np.minimum(abs(np.diff(x,axis=0)),45.)**2,axis=1))
def offset(matrices,reference,fitmask):
    u=np.array([delta(x) for x in matrices])
    norm=u/(1+np.percentile(u,90,axis=1))[:,None]
    avg=np.mean(norm[fitmask] if np.any(fitmask) else norm,axis=0)
    lower,upper=reference-6,reference+5
    smooth=gaussian_filter1d(avg,1.1)
    c=int(np.argmax(smooth[lower:upper+1])+lower+1)
    return c,avg
def percentile_time(curve,p):
    hit=np.flatnonzero(curve>=p)
    if len(hit)==0 or hit[0]==0:return np.nan
    j=hit[0]
    return (j-1)+(p-curve[j-1])/(curve[j]-curve[j-1])
def motion(x,c,fps=60.):
    # Exposure window indexed relative to estimated typical image change within this recording.
    v=x[c-9:c+7]
    assert len(v)==16,(c,len(x))
    a=np.median(v[:4],0);b=np.median(v[11:15],0)
    diff=b-a;w=np.clip(diff,-32,32)
    # Endpoints define a scalar image index, not a key depth.
    contrast=np.sqrt(np.mean(w*w))
    proj=np.sum((v-a)*w,axis=1)/max(1e-7,float(np.dot(diff,w)))
    smooth=isotonic_regression(np.clip(proj,0.,1.)).x
    t1=percentile_time(smooth,.2);t2=percentile_time(smooth,.8)
    ms=(t2-t1)*1000/fps
    refnoise=np.sqrt(np.mean(np.minimum(abs(v[:4]-a),32)**2))
    progress=np.maximum(np.diff(smooth),0)
    d=delta(v)
    two=np.sqrt(np.mean(np.minimum(abs(v[2:]-v[:-2]),45.)**2,axis=1))
    usage=(d.max()+.25)/(np.sum(d)+1.)
    valid=bool(contrast>=1 and 0<ms<180 and np.isfinite(ms))
    # All continuous auxiliary terms are usable even when a formal crossing cannot be defined.
    features=dict(logpeak=np.log1p(d.max()),logpeak2=np.log1p(two.max()),logmotion=np.log1p(d.sum()),
                  logcontrast=np.log1p(contrast),concentration=usage,rate2=(two.max()+.25)/(np.sum(two)+1.),
                  early=np.log1p(np.mean(d[1:6])),near=np.log1p(np.mean(d[6:12])),late=np.log1p(np.mean(d[12:])),
                  jump=float(max(progress)),pnorm=float(np.sqrt((progress**2).sum())),preNoise=np.log1p(refnoise),
                  peakslope=np.log1p((d.max()+.2)/(contrast+1)),logspeed=np.log10(1000/ms) if valid else 1.4)
    info=dict(valid=valid,ms=ms if valid else np.nan,t1=t1 if valid else np.nan,t2=t2 if valid else np.nan,
          contrast=contrast,refnoise=refnoise,thin=bool(valid and (t2-t1)<3))
    return info,features,proj,smooth,d

SEED=20261221
REPS=500
NVALS=(34,68,136,272,578)
# Features omit note, identity, timestamp, surrounding-note gaps and acoustic level.
DYNAMIC=['logpeak2','concentration','rate2','early','near','late','jump','logspeed']
MOTION=['key_'+k for k in DYNAMIC]+[p+'_'+k for p in ['tip','wide']for k in ['logpeak2','rate2','early','near','late']]
MOTION_CORE=['key_'+k for k in DYNAMIC]
METHODS=('mean','median','key_only','log_time','motion','motion_key')
def pack(df):
    y=df.db.values.astype(float) if 'db' in df else None
    valid=(df.valid & df.ms.notna()).to_numpy()
    p=(df.note.to_numpy(dtype=float)-60)/12
    K=np.stack([p,p*p,np.sin(2*np.pi*p),np.cos(2*np.pi*p)],axis=1)
    V=df[MOTION].to_numpy(dtype=float) if set(MOTION)<=set(df.columns) else None
    x=df.key_logspeed.to_numpy(float)
    return dict(y=y,valid=valid,n=len(df),features=dict(key_only=K,log_time=x[:,None],motion=V,motion_key=np.hstack([K,V])if V is not None else None,core=df[MOTION_CORE].to_numpy(dtype=float)))
def fit(a,ix,method):
    y=a['y'][ix];base=float(y.mean())
    if method in ('mean','median'):return {'method':method,'base':base if method=='mean' else float(np.median(y))}
    mask=np.ones(len(ix),bool) if method=='key_only' else a['valid'][ix]
    x=a['features'][method][ix][mask];v=y[mask]
    mu=x.mean(axis=0);sd=x.std(axis=0)
    sd[sd<1e-8]=1
    z=np.clip((x-mu)/sd,-4,4) if method!='log_time' else (x-mu)/sd
    ridge=0 if method=='log_time' else .35
    cov=z.T@z/len(v);src=z.T@(v-v.mean())/len(v)
    coefs=np.linalg.solve(cov+np.eye(z.shape[1])*(ridge+1e-12),src)
    return dict(method=method,base=base,lower=float(y.min()),upper=float(y.max()),target=float(v.mean()),mu=mu.tolist(),sd=sd.tolist(),beta=coefs.tolist(),ridge=ridge)
def predict(m,b):
    meth=m['method']
    if meth in ('mean','median'):return np.full(b['n'],m['base'])
    x=b['features'][meth];z=(x-m['mu'])/m['sd']
    if meth!='log_time':z=np.clip(z,-4,4)
    y=np.clip(m['target']+z@np.array(m['beta']),m['lower'],m['upper'])
    if meth!='key_only':y[~b['valid']]=m['base']
    return y
def fit_all(train,methods=METHODS):
    a=pack(train);return {k:fit(a,np.arange(a['n']),k) for k in methods}
def curve(train,test,sizes=NVALS,methods=METHODS,reps=REPS):
    a=pack(train);b=pack(test);rng=np.random.default_rng(SEED)
    order=np.stack([rng.permutation(len(train)) for _ in range(reps)])
    store={}
    for n in sizes:
        for k in methods:
            rep=reps if n<len(train) else 1
            store[k+'_'+str(n)]=np.stack([predict(fit(a,ix[:n],k),b) for ix in order[:rep]])
    return store

def features(frame_window,center,note):
    """One grayscale window, 60 Hz, 144 rows by 72 columns around three white keys.
    center is the approximate visual onset, not an acoustic measurement.
    """
    assert frame_window.ndim==3 and tuple(frame_window.shape[1:])==(144,72)
    row=dict(note=note)
    for name,values in zip(('key','tip','wide'),patches(frame_window)):
        info,f,_,_,_=motion(values,center)
        if name=='key':row.update(info)
        row.update({name+'_'+k:v for k,v in f.items()})
    return {k:row[k]for k in ['note','valid','ms',*MOTION]}

def ridge(train,test,method="motion_key"):
    if method not in ('motion_key','motion'):raise ValueError(method)
    train=pack(train)
    params=fit(train,np.arange(train['n']),method)
    return predict(params,pack(test)),params
