"""Sanity checks on synthetic brightness ramps. These data are not reported as study outcomes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np,pandas as pd
from video import features,ridge,MOTION
from edge import transit
def main():
    values=[];t=np.arange(36)
    assert len(MOTION)==18
    for i in range(12):
        ramp=np.clip((t-12)/(4+i*.25),0,1)
        z=np.full((len(t),144,72),189,dtype='uint8')
        z[:,50:112,26:45]=np.rint(198-119*ramp)[:,None,None]
        s=features(z,16,60+i);s['db']=-13-i*.5
        values.append(s)
    table=pd.DataFrame(values);assert table.valid.all()
    test=table.iloc[8:].drop(columns='db');train=table.iloc[:8]
    for k,n in [('motion',18),('motion_key',22)]:
        y,p=ridge(train,test,k)
        assert len(p['beta'])==n and y.shape==(4,)and np.isfinite(y).all()
    ed=85+210*np.clip((np.arange(120)-45)/12,0,1)
    assert abs(transit(ed,240,85,210)['duration']-30)<1e-5
    if '--temporal'in sys.argv:
        from temporal import time_grid,predict_once
        X=time_grid(z,16);assert X.shape==(54,15)
        batch=np.stack([X*(.94+i*.01)for i in range(10)])
        pred,params=predict_once(batch[:8],train.db.to_numpy(),batch[8:],20261221)
        assert pred.shape==(2,)and np.isfinite(pred).all()
    print('Input shapes, regressions and requested temporal check passed.')
if __name__=='__main__':main()
