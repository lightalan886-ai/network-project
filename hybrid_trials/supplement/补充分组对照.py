"""复跑存档基准，补做两种统一启用规则下的分组对照。只在临时目录编译。"""
import csv, tempfile, os, subprocess, hashlib
from pathlib import Path
from statistics import mean,stdev
from math import sqrt
from concurrent.futures import ThreadPoolExecutor

here=Path(__file__).resolve().parent
home=here.parents[1]/'hybrid_trials'
compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def main():
    with (home/'runs.csv').open(encoding='utf-8-sig') as f:
        saved={(r['scene'],float(r['rho']),int(r['seed'])):r for r in csv.DictReader(f)
               if r['method']=='HYBRID' and r['N']=='20'}
    cases=[(s,r,k) for s,R in [('region',[.10,.30,.50,.60]),('iid',[.30,.60])] for r in R for k in range(8101,8121)]
    modes=['HYBRID','OPEN_FIT','OPEN_RAND']
    with tempfile.TemporaryDirectory() as path:
        p=Path(path)
        files=[]
        for name in ['PilotEngine.cs','Feedback.cs','Selector.cs','Replay.cs']:
            a=home/name
            print(name,hashlib.sha256(a.read_bytes()).hexdigest())
            s=a.read_text(encoding='utf-8-sig')
            if name=='Feedback.cs':
                # 两个新对照在正常验证时点一律放行，保持 HYBRID 的二分、扫描和恢复路径。
                # 随机对照按仿真种子建立独立的公共随机流。每 128 个合格轮次重新均分。
                def change(old,new):
                    nonlocal s
                    assert s.count(old)==1,old
                    s=s.replace(old,new)
                change('sealed class Feedback {','''sealed class Feedback {
    public static int arm;
    public static Random shuffle;''')
                change('Enabled=force ||','Enabled=arm!=0 || force ||')
                change('int[] Fit(){','''int[] Fit(){
        if(arm==2){
            int[] shuffled=new int[n];
            for(int i=0;i<n;i++){
                int pos=shuffle.Next(i+1);
                shuffled[i]=shuffled[pos];
                shuffled[pos]=i%Columns;
            }
            return shuffled;
        }''')
            if name=='PilotEngine.cs':
                old='string m=a[0];'
                assert s.count(old)==1
                s=s.replace(old,old+'''
        Feedback.arm=int.Parse(a[18]);
        Feedback.shuffle=new Random(int.Parse(a[7])+3200000);''')
            (p/name).write_text(s,encoding='utf8')
            files.append(name)
        subprocess.run([str(compiler),'/nologo','/optimize+','/out:trial.exe']+files,cwd=p,check=True)
        def job(case):
            scene,rho,seed=case
            orig=saved[case]
            cmd='\n'.join(f'HYBRID 20 {rho} 50 0 0 200000 {seed} 10000 0.05 {0 if scene=="iid" else 0.3} 0.6 2 16 0 iid 0 0 {arm}' for arm in range(3))+'\n'
            res=subprocess.run([str(p/'trial.exe')],cwd=p,input=cmd,capture_output=True,text=True,check=True)
            out=[]
            for arm,line in zip(modes,res.stdout.splitlines(),strict=True):
                t=list(map(int,line.split(',')))
                assert t[31]==int(orig['signature']) and t[0]+t[1]==t[7] and t[26]+t[10]==t[9]+t[25]
                if arm=='HYBRID':
                    assert t[7]/40000==float(orig['V5']) and t[14]==int(orig['scans']) and t[6]/40000==float(orig['V0'])
                else:
                    assert t[4]==t[5] and t[4]>0
                out.append(dict(scene=scene,N=20,rho=rho,seed=seed,method=arm,V5=t[7]/40000,V0=t[6]/40000,
                    over5_count=t[7],scans=t[14],multi_failed=t[15],local_poll_slots=t[16],validations=t[5],enabled=t[4],
                    first_validation=t[28],first_scan=t[30],signature=t[31]))
            return out
        with ThreadPoolExecutor(max_workers=4) as pool:
            data=[r for rows in pool.map(job,cases) for r in rows]
    assert len(data)==360
    with (here/'补充分组对照.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=data[0].keys())
        w.writeheader()
        w.writerows(data)
    print('通过 120 次基准回放和 240 次补充仿真。')
    for s,r,k in cases[::20]:
        d={m:[x['V5'] for x in data if (x['scene'],x['rho'],x['method'])==(s,r,m)] for m in modes}
        z=[x-y for x,y in zip(d['OPEN_RAND'],d['OPEN_FIT'])]
        print(s,r,[mean(d[m]) for m in modes],mean(z),2.093024*stdev(z)/sqrt(20),sum(x>0 for x in z))
if __name__=='__main__':main()
