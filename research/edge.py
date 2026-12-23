"""Measure the downward transit of the front key edge, independent of its spatial scale."""
import numpy as np
from scipy.ndimage import gaussian_filter1d,median_filter

def front(m,rest=82,travel=210):
    # Horizontally pool the central area. The bottom of the bright bevel gives a negative gradient.
    x=np.median(m,axis=-1)
    g=-gaussian_filter1d(x.astype(float),max(travel*.019,1.),axis=1,order=1)
    lo,hi=max(0,int(rest-.16*travel)), min(g.shape[1],round(rest+1.29*travel))
    g=g[:,lo:hi]
    strong=(g>=np.maximum(np.max(g,axis=1,keepdims=True)*.13,90/travel))
    p=(g[:,1:-1]>=g[:,:-2])&(g[:,1:-1]>g[:,2:])&strong[:,1:-1]
    # Prefer the deepest clear edge with temporal continuity rather than the brightest reflection.
    pts=[]; back=[]
    for k,row in enumerate(p):
        a=np.flatnonzero(row)+1
        if not len(a):a=np.array([g[k].argmax()])
        v=np.minimum(g[k,a]*travel/200,1.)+2*a/travel
        if k:
            dist=abs(a[:,None]-pts[-1][None,:])/travel
            route=cost[None,:]-3*dist-35*np.maximum(dist-.23,0)**2
            back.append(route.argmax(axis=1))
            v+=route.max(axis=1)
        cost=v
        pts.append(a)
    j=cost.argmax(); out=[]
    for k in range(len(pts)-1,-1,-1):
        out.append(pts[k][j]+lo)
        if k:j=back[k-1][j]
    return np.array(out[::-1])
def transit(y,fps,rest=82,travel=210,bounds=(.2,.8)):
    """Downward edge in a short video window. Position scale local to each stroke."""
    z=median_filter(y.astype(float),size=3,mode='nearest')
    high=rest+.5*travel
    cross=np.flatnonzero((z[:-1]<high)&(z[1:]>=high))
    if not len(cross): raise ValueError('no downward crossing')
    i=max(cross,key=lambda j: np.median(z[j+1:j+1+round(.04*fps)])-np.median(z[max(0,j-round(.04*fps)):j+1]))
    low=np.median(z[max(0,i-round(.15*fps)):max(1,i-round(.08*fps))])
    deep=np.percentile(z[i:min(len(z),i+round(.06*fps))],90)
    def interp(h):
        idx=np.flatnonzero((z[:-1]<h)&(z[1:]>=h))
        if not len(idx):raise ValueError('incomplete stroke')
        j=idx[np.argmin(abs(idx-i))]
        return float(j+(h-z[j])/(z[j+1]-z[j]))
    t1,t2=[interp(low+b*(deep-low)) for b in bounds]
    if t2<=t1 or deep-low<.5*travel:raise ValueError('invalid depth or time')
    return dict(t1=t1,t2=t2,duration=1000*(t2-t1)/fps,rest=low,depth=deep-low,mid=interp(low+.5*(deep-low)))
