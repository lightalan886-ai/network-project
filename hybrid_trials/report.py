from run import *
import json
from collections import defaultdict
G=defaultdict(dict)
for x in read('runs'):
 k=x['scene'],int(x['N']),float(x['rho'])
 G[k][x['method'],int(x['seed'])]=x
assert len(G)==68
A='RR MAF ZW LZW GZW DELTA-pess DELTA-opt DELTA-fixed BI 新版 旧版全局二分 跳过前置二分 全程随机重传'.split()
S=[];B=[];P=[];Z=[]
for (scene,n,r),g in G.items():
 assert len(g)==260
 def col(m,y='V5'):return [float(g[m,s][y]) for s in range(8101,8121)]
 h=col('HYBRID')
 base=dict(scene=scene,N=n,rho=r,lambda_node=r/n)
 for i,m in enumerate(M):
  v=col(m);d=[a-b for a,b in zip(h,v)]
  u=st.mean(d);b=2.093024*st.stdev(d)/math.sqrt(20)
  S.append(dict(**base,method=m,label=A[i],V5=st.mean(v),sd=st.stdev(v),V0=st.mean(col(m,'V0')),scans=st.mean(col(m,'scans')),diff_pp=u,low=u-b,high=u+b,wins=sum(a<0 for a in d),ties=d.count(0)))
 for s in range(8101,8121):
  assert len({g[m,s]['signature'] for m in M})==1
  Z.append(dict(**base,seed=s,**{a:g[m,s]['V5'] for m,a in zip(M,A)}))
 for dest,j in [(B,list(range(10))),(P,[7,8,12,11,10,9])]:
  dest.append(dict(**base,**{A[i]:st.mean(col(M[i])) for i in j}))
 if r==.5 or r in [.1,.2,.3,.4,.6]:
  print(scene,n,r,*[round(st.mean(col(m)),4) for m in ['MAF','DELTA','BI','LEARN','DIRECT','LEGACY','HYBRID']],S[-5]['wins'],S[-5]['ties'])
for name,t in [('summary',S),('主实验',B),('消融',P),('逐种子',Z)]:save(name,t)
for sc in ('iid','region'):
 for m in ['BI','LEARN','DIRECT','LEGACY']:
  a=[x for x in S if x['scene']==sc and x['method']==m]
  print(sc,m,sum(x['diff_pp']<0 for x in a),sum(x['diff_pp']==0 for x in a))
html=Path('page.txt').read_text(encoding='utf-8-sig').replace('DATAJSON',json.dumps([S,A,Z],ensure_ascii=False))
Path('双场景报告.html').write_text(html,encoding='utf8')
