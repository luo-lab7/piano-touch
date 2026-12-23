"""Independent time-series comparison. Optional PyTorch dependency."""
import numpy as np
import torch
from torch import nn
torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)
RUNS=12
UPDATES=160
SIZE=32
LR=.003
def time_grid(raw,center):
    # Pool 144x72 image into 9 vertical bands and 3 key-width columns. Use 16 frames.
    b=raw[center-9:center+7].astype('float32')
    assert 12<=center<=25 and b.shape==(16,144,72)
    def bands(z):
        return np.log1p(np.mean(abs(z).reshape(len(z),9,16,3,24),axis=(2,4))).reshape(len(z),-1)
    one=bands(np.diff(b,axis=0))
    two=bands(b[2:]-b[:-2])
    return np.concatenate([one,np.vstack([two[:1],two])],axis=1).T.copy()
def net():
    return nn.Sequential(nn.Conv1d(54,20,3,padding=1),nn.SiLU(),nn.Conv1d(20,16,3,padding=1),nn.SiLU(),
                        nn.AdaptiveAvgPool1d(3),nn.Flatten(),nn.Linear(48,12),nn.SiLU(),nn.Linear(12,1))
def predict_once(A,Y,B,seed):
    torch.manual_seed(seed)
    mean=A.mean(axis=(0,2),keepdims=True)
    sd=np.maximum(.05,A.std(axis=(0,2),keepdims=True))
    X=torch.from_numpy(np.clip((A-mean)/sd,-5,5))
    X2=torch.from_numpy(np.clip((B-mean)/sd,-5,5))
    Y=Y.astype('float32')
    target=torch.from_numpy((Y-Y.mean())/max(.1,Y.std()))
    f=net()
    optimizer=torch.optim.AdamW(f.parameters(),lr=LR,weight_decay=.015)
    for j in range(UPDATES):
        k=torch.randint(len(X),(SIZE,))
        z=f(X[k]).flatten()
        loss=nn.functional.smooth_l1_loss(z,target[k])
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
    f.eval()
    with torch.no_grad():pred=f(X2).flatten().numpy()*max(.1,Y.std())+Y.mean()
    return pred,{'input_mean':mean,'input_scale':sd,'db_mean':Y.mean(),'db_sd':Y.std(),**{k:v.detach().numpy() for k,v in f.state_dict().items()}}
