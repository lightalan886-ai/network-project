import csv,statistics as st,subprocess,os,math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.chdir(Path(__file__).resolve().parent)
def read(f):return list(csv.DictReader(open(f+'.csv',encoding='utf-8-sig')))
def save(f,rows):
 with open(f+'.csv','w',encoding='utf-8-sig',newline='') as h:
  w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def key(r):return int(r['figure']),int(r['N']),float(r['rho'])
tune={(key(r),r['method']):(r['p1'],r['p2']) for r in read('tuning') if r['rank']=='1'}
cases={key(r):r for r in read('thresholds') if r['figure']=='6' or int(r['N']) in [10,30,40,50]}
M='RR MAF ZW LZW GZW PESS OPT DELTA BI HYBRID LEGACY DIRECT LEARN'.split()
T=200000
def job(task):
 k,s,scene=task;f,n,r=k;cmd=[];rows=[]
 for m in M:
  a,b=tune[k,m] if m in ['ZW','LZW','GZW'] else (0,0)
  K=int(cases[k][m.lower()]) if m in ['PESS','OPT'] else 5*n//2
  engine='DELTA' if m in ['PESS','OPT'] else m
  cmd.append(f"{engine} {n} {r} {K} {a} {b} {T} {s} 10000 0.05 {0 if scene=='iid' else 0.3} 0.6 2 16 0 iid 0 0")
  rows.append(dict(scene=scene,figure=f,N=n,rho=r,seed=s,method=m,K=K,p1=a,p2=b))
 x=subprocess.run([str(Path('exp.exe').resolve())],input='\n'.join(cmd)+'\n',capture_output=True,text=True)
 if x.returncode:raise RuntimeError((task,x.stderr))
 for d,l in zip(rows,x.stdout.splitlines(),strict=True):
  v=list(map(int,l.split(',')));assert v[0]+v[1]==v[7] and v[26]+v[10]==v[9]+v[25]
  d.update(V0=v[6]*100/(T*n),V5=v[7]*100/(T*n),scans=v[14],bt_pct=v[19]*100/T,signature=v[31])
 assert len({d['signature'] for d in rows})==1
 return rows
if __name__=='__main__':
 subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/optimize+','/out:exp.exe',*map(str,Path('.').glob('*.cs'))],check=True)
 with ThreadPoolExecutor(6) as pool:
  rows=[d for batch in pool.map(job,[(k,s,scene) for scene in ['region','iid'] for k in cases for s in range(8101,8121)]) for d in batch]
 save('runs',rows)
 print(len(rows))
