"""从原始记录重算论文表格与配对区间。只需 Python 3.10 以上的标准库。"""
from pathlib import Path
from statistics import mean,stdev
from math import sqrt,ceil
from collections import defaultdict,Counter
import csv

here=Path(__file__).resolve().parent
root=here.parents[1]
D=root/'delta_trials'
E=D/'exit_runs'
H=root/'hybrid_trials'
def read(f):
    with f.open(encoding='utf-8-sig') as fp: return list(csv.DictReader(fp))
def index(rows,keys):
    result={keys(r):r for r in rows}
    assert len(rows)==len(result)
    return result
def pair(x,y):
    d=[a-b for a,b in zip(x,y,strict=True)]
    n=len(d)
    t={12:2.20098516,20:2.09302405,24:2.06865761}[n]
    v=mean(d)
    q=t*stdev(d)/sqrt(n)
    return (v,v-q,v+q,sum(a>0 for a in d),d.count(0))
def col(rows,c):
    return [float(r[c]) for r in rows]
def pct(rows,c):
    return [100*float(r[c]) for r in rows]

hold=index([d for f in sorted((D/'final_runs').glob('holdout_r*.csv')) for d in read(f)],
           lambda r:(float(r['load']),r['method'],int(r['seed'])))
def small(r,m,c='over5'):
    a=[hold[r,m,k] for k in range(13,25)]
    return pct(a,c) if c=='over5' else col(a,c)
assert len(hold)==192
cr=defaultdict(list)
for rho,suffix in [(.5,''),(.8,'_r0.800')]:
    for r in read(D/('cr_episodes_cold'+suffix+'.csv')):
        if int(r['left_boundary'])==0 and int(r['acked'])==1:
            assert int(r['observed_cr_slots'])==1+sum(int(r[x]) for x in ['idle','collision','erasure'])
            cr[rho,r['method']].append(r)
def first(rho,m):
    a=cr[rho,m]
    v=sorted(col(a,'observed_cr_slots'))
    return [len(a),mean(v),v[ceil(.95*len(v))-1],*[mean(col(a,c)) for c in ['idle','collision','erasure']]]
sw=index(read(E/'runs.csv')+read(E/'ablation_runs.csv'),lambda r:(r['scenario'],r['method'],int(r['seed'])))
ph=index(read(E/'phases.csv')+read(E/'ablation_phases.csv'),lambda r:(r['scenario'],r['method'],int(r['seed']),int(r['part'])))
def series(s,m,c='over5',seg=None):
    a=[sw[s,m,k] if seg is None else ph[s,m,k,seg] for k in range(61,85)]
    return pct(a,c) if c in ['over5','poll_fraction'] else col(a,c)
scenes=['main','medium','heavy','burst','near']
for s in scenes:assert series(s,'round_robin')==series(s,'alarm_rr')
assert len(sw)==624
dev=read(E/'dev_runs.csv')
dv={m:mean(pct([r for r in dev if r['method']==m],'over5')) for m in ('old','streak3','streak4','pool8','pool16')}
assert len(dev)==60 and min(dv,key=dv.get)=='pool16'
def key(r):return r['scene'],int(r['N']),round(float(r['rho']),6),r['method'],int(r['seed'])
h=index(read(H/'runs.csv'),key)
u=index(read(here/'补充分组对照.csv'),key)
methods='RR MAF ZW LZW GZW PESS OPT DELTA BI HYBRID LEGACY DIRECT LEARN'.split()
settings=[(20,k/50) for k in range(1,31)]+[(n,.5) for n in (10,30,40,50)]
assert len(h)==17680 and len(u)==360
for s in ('region','iid'):
    for n,r in settings:
        for seed in range(8101,8121):
            assert len({h[s,n,r,m,seed]['signature'] for m in methods})==1
for (s,n,r,m,k),v in u.items():
    base=h[s,n,r,'HYBRID',k]
    assert v['signature']==base['signature'] and int(v['over5_count'])/40000==float(v['V5'])
    if m=='HYBRID':assert all(float(v[c])==float(base[c]) for c in ['V5','V0','scans'])
def vec(s,r,m,n=20,c='V5',data=h):return [float(data[s,n,r,m,k][c]) for k in range(8101,8121)]
def avg(*a,**kw):return mean(vec(*a,**kw))
def gains(r,n=20,s='region'):return pair(vec(s,r,'BI',n),vec(s,r,'HYBRID',n))
mnames={'DELTA-pess':'PESS','DELTA-opt':'OPT','DELTA-fixed':'DELTA'}
errors=defaultdict(list)
for a in read(H/'原图对照.csv'):
    n,r=int(a['N']),round(float(a['rho']),6)
    if a['d']!='5' or a['visible']!='1' or (n,r) not in settings:continue
    if a['figure']=='7' and n==20:continue
    m=mnames.get(a['method'],a['method'])
    errors[m].append(abs(100*float(a['paper'])-avg('iid',r,m,n)))
extras=[('region',r) for r in [.1,.3,.5,.6]]+[('iid',r) for r in [.3,.6]]
def extra(s,r):
    vals=[vec(s,r,m,data=u) for m in ['HYBRID','OPEN_FIT','OPEN_RAND']]
    return [*[mean(x) for x in vals],*pair(vals[2],vals[1])]
def report():
    print('固定负载    DELTA、逐个重试、BI、RR，DELTA 减 BI 的差与区间、胜数、平数')
    for r in (.5,.6,.7,.8):
        a=[small(r,m) for m in ['random','poll','bisect','round_robin']]
        print(r,[mean(x) for x in a],pair(a[0],a[2]),[mean(small(r,m,'mean_age')) for m in ['bisect','round_robin']])
    print('首次确认    完整 CR 次数、均值、P95、空闲、碰撞、擦除')
    for r in (.5,.8):
        for m in ['random','bisect','poll']:print(r,m,first(r,m))
    print('五个退出规则的开发均值（%）',dv)
    print('变载    BI、旧规则、累计 16 轮、RR')
    for s in scenes:print(s,[mean(series(s,m)) for m in ['bisect','old','pool16','round_robin']])
    for m in ['bisect','old','min_hold','round_robin','pool16','alarm_rr']:
        print(m,mean(series('main',m)),mean(series('main',m,'attempts_per_slot')),pair(series('main',m),series('main','pool16')))
        if m in ['old','pool16','min_hold']:
            print([mean(series('main',m,'over5',j)) for j in (1,2,3)],mean(series('main',m,'exits',2)),mean(series('main',m,'delay',3)))
    print('仅延长停留时间，旧规则减 min_hold 的均值、95% 区间及胜平数',pair(series('main','old'),series('main','min_hold')))
    print('图上可读点    点数、平均与最大绝对误差')
    for m,v in errors.items():print(m,len(v),mean(v),max(v))
    print('双场景    独立与区域 V(5)，区域扫描启动次数')
    for m in methods:print(m,avg('iid',.3,m),avg('region',.3,m),avg('region',.3,m,c='scans'))
    for s in ['iid','region']:
        d=[gains(r,n,s)[0] for n,r in settings]
        print(s,Counter((x>0)-(x<0) for x in d),min(d),max(d))
        print('无扫描的种子数',sum(x==0 for n,r in settings for x in vec(s,r,'HYBRID',n,'scans')))
    for r in [.1,.3,.5,.52,.54,.6]:
        print(r,[avg('region',r,m) for m in ['LEARN','DIRECT','LEGACY','HYBRID']],gains(r))
    print('区域报警，固定负载 0.50    节点数、MAF、BI、HYBRID、BI 减 HYBRID 与区间、胜数、平数')
    for n in [10,20,30,40,50]:
        print(n,[avg('region',.5,m,n) for m in ['MAF','BI','HYBRID']],gains(.5,n))
    print('区域报警，固定节点数 20    负载、DELTA、BI、HYBRID、BI 减 HYBRID 与区间、胜数、平数')
    for n,r in settings[:30]:print(r,[avg('region',r,m) for m in ['DELTA','BI','HYBRID']],gains(r))
    print('额外对照    HYBRID、定期学习、定期随机、随机减学习差值和区间、胜数、平数')
    for s,r in extras:
        print(s,r,extra(s,r),[avg(s,r,'HYBRID',c=c,data=u) for c in ['scans','multi_failed','local_poll_slots']])
    print('补充实验中首次触发扫描的等待时间与多组失败开销（20 节点，区域报警）')
    for r in (.30,.60):
        elapsed=vec('region',r,'HYBRID',c='first_scan',data=u)
        assert min(elapsed)>10000
        print('负载',r,'从预热结束到首次触发扫描，平均经过的时隙数',mean(elapsed)-10000)
        for m in ['HYBRID','OPEN_FIT','OPEN_RAND']:
            print(m,'多组失败次数、局部轮询时隙数',[avg('region',r,m,c=c,data=u) for c in ['multi_failed','local_poll_slots']])
if __name__=='__main__':report()
