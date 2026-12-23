"""可复算的触键模型。Python 3.10+，无第三方依赖。

python touchlab.py
python touchlab.py --speed 0.3482
python touchlab.py --input examples/presses.csv --output new_levels.csv
"""
from pathlib import Path
from math import log10, floor, isfinite
from statistics import fmean,median
from bisect import bisect_left,bisect_right
import argparse,csv,json
ROOT=Path(__file__).resolve().parent
def rows(path):
    with open(path,encoding="utf-8-sig",newline="")as f:return list(csv.DictReader(f))
def clip(x,lo,hi):return max(lo,min(hi,x))
def subframe(edge,fps=240000/1001,rest=85,travel=210):
    """由已追踪的边缘像素求局部 20%~80% 用时。像素纵轴朝下。"""
    z=[median((edge[max(0,i-1)],v,edge[min(i+1,len(edge)-1)]))for i,v in enumerate(edge)]
    def crossing(h):return [i for i in range(len(z)-1)if z[i]<h<=z[i+1]]
    mid=crossing(rest+.5*travel)
    if not mid:raise ValueError("未穿过参考中点")
    def strength(i):
        n=round(.04*fps)
        return median(z[i+1:i+1+n])-median(z[max(0,i-n):i+1])
    i=max(mid,key=strength)
    low=median(z[max(0,i-round(.15*fps)):max(1,i-round(.08*fps))])
    a=sorted(z[i:i+round(.06*fps)])
    k=.9*(len(a)-1)
    deep=a[floor(k)]+(k-floor(k))*(a[min(floor(k)+1,len(a)-1)]-a[floor(k)])
    def cut(h):
        cand=crossing(h)
        if not cand:raise ValueError("找不到阈值交点")
        j=min(cand,key=lambda j:abs(j-i))
        return j+(h-z[j])/(z[j+1]-z[j])
    t1,t2=(cut(low+x*(deep-low))for x in (.2,.8))
    if t2<=t1 or deep-low<.5*travel:raise ValueError("键程无效")
    return (t2-t1)*1000/fps
class Model:
    def __init__(self,train):
        x=[log10(1000/float(s["middle_ms"]))for s in train]
        y=[float(s["measured_dbfs"])for s in train]
        self.mean=fmean(y);self.lo=min(y);self.hi=max(y);u=fmean(x)
        self.a=sum((xx-u)*(yy-self.mean)for xx,yy in zip(x,y))/sum((xx-u)**2 for xx in x)
        self.b=self.mean-self.a*u
    def predict(self,ms):
        if ms in (None,""):return self.mean
        t=float(ms)
        if not isfinite(t)or t<=0:raise ValueError("用时应是正数，缺失时请留空")
        return clip(self.a*log10(1000/t)+self.b,self.lo,self.hi)
    def evaluate(self,t):
        err=[abs(self.predict(r["middle_ms"])-float(r["measured_dbfs"]))for r in t]
        return dict(n=len(err),mae_db=fmean(err),mean_baseline_db=fmean(abs(self.mean-float(r["measured_dbfs"]))for r in t),missing=sum(not r["middle_ms"]for r in t))
def mapping(v,reference,model):
    """速度的并列中秩转为虚拟钢琴用时；无可靠速度时保留起音并回退。"""
    if v in (None,""):return None,None,model.mean
    v=float(v)
    if not isfinite(v)or v<=0:raise ValueError("速度必须是正数，单位 m/s")
    q=(bisect_left(reference,v)+bisect_right(reference,v))/(2*len(reference))
    ms=70-48*q
    return q,ms,model.predict(ms)
def experiment():
    table=rows(ROOT/"data/piano.csv")
    groups={k:[r for r in table if r['group']==k]for k in ['train','same_day','later']}
    model=Model(groups['train'])
    reference=[float(r['v_mps'])for r in rows(ROOT/'data/sorted_reference.csv')]
    assert len(reference)==3939 and sorted(reference)==reference
    return model,reference,groups
def analyze(src,dst,model,ref):
    data=rows(src)
    if not data or 'velocity_m_s'not in data[0]:raise ValueError("输入表需要 velocity_m_s 列")
    with open(dst,'x',encoding='utf-8-sig',newline='')as f:
        fields=[s for s in data[0]if s not in ['percentile','virtual_ms','control_dbfs']]
        wr=csv.DictWriter(f,fieldnames=fields+['percentile','virtual_ms','control_dbfs'])
        wr.writeheader()
        for s in data:
            q,t,level=mapping(s['velocity_m_s'],ref,model)
            wr.writerow({**s,'percentile':q,'virtual_ms':t,'control_dbfs':level})
def verify():
    m,ref,g=experiment();edges=rows(ROOT/'data/edge.csv')
    assert [len(g[k])for k in ('train','same_day','later')]==[34,24,60]
    assert len(edges)==120
    for item in g['train']+g['same_day']:
        t=subframe([float(r[item['example']])for r in edges])
        assert abs(t-float(item['middle_ms']))<1e-6
    assert abs(m.a-19.7055758)<1e-5 and abs(m.b+44.3322699)<1e-5
    for k,truth in [('same_day',1.06494452),('later',2.39741309)]:
        res=m.evaluate(g[k]);assert abs(res['mae_db']-truth)<1e-6
        print(k,res)
    examples=rows(ROOT/'examples/presses.csv')
    known=0;assert len(examples)==194
    for r in examples:
        q,t,l=mapping(r['velocity_m_s'],ref,m)
        if t is not None:
            known+=1;assert abs(q-float(r['percentile']))<1e-6 and abs(t-float(r['virtual_ms']))<1e-5
        else:assert not r['percentile'] and not r['virtual_ms']
        assert abs(l-float(r['control_dbfs']))<1.1e-6
    assert known==167 and abs(mapping(.3482,ref,m)[2]+12.012538)<.000001
    print('194 events,',known,'speed estimates,',len(examples)-known,'fallbacks')
    err=rows(ROOT/'data/external_errors.csv');assert len(err)==85
    for k,v in [('motion',4.02727),('motion_key',3.72053),('temporal',4.92221),('motion_key_34',4.53900)]:
        s=fmean(float(a[k])for a in err)
        assert abs(s-v)<.0001,(k,s)
        print(k,round(s,5))
    print('All checks passed.')
if __name__=='__main__':
    u=argparse.ArgumentParser(description=__doc__)
    u.add_argument('--speed',type=float)
    u.add_argument('--input',type=Path)
    u.add_argument('--output',type=Path)
    args=u.parse_args();m,ref,_=experiment()
    if args.speed is not None:
        q,t,l=mapping(args.speed,ref,m)
        print(json.dumps({'percentile':q,'virtual_ms':t,'control_dbfs':l},indent=2))
    elif args.input or args.output:
        if not(args.input and args.output):u.error('需同时给出输入路径和新的输出路径')
        analyze(args.input,args.output,m,ref)
    else:verify()
