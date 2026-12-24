// Windows accelerator for run.py. All measurements are post-feedback.
// method N rho K p1 p2 T seed warmup epsilon alpha coverage H W mapError [trace]
using System;
using System.Globalization;
using System.Runtime.CompilerServices;
class Engine {
    const int MaxN=50;
    struct Stream {
        ulong s;
        public Stream(ulong seed) { s = seed; for(int i=0;i<10;i++) U(); }
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public double U() {
            ulong x=s;
            x ^= x>>12; x ^= x<<25; s=x^(x>>27);
            return ((s*2685821657736338717UL)>>11)*1.11022302462515654e-16;
        }
    }
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    static int Count(ulong x) {
        x -= (x>>1)&0x5555555555555555UL;
        x = (x&0x3333333333333333UL)+((x>>2)&0x3333333333333333UL);
        return (int)((((x+(x>>4))&0x0f0f0f0f0f0f0f0fUL)*0x0101010101010101UL)>>56);
    }
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    static ulong First(ulong x) { return x & (0UL-x); }
    static ulong Draw(ulong eligible, double p, ref Stream rng) {
        if(p==1) return eligible;
        ulong tx=0;
        for(ulong x=eligible; x!=0; x &= x-1)
            if(rng.U()<p) tx |= First(x);
        return tx;
    }
    static double Probability(int n,double a,double e,bool early) {
        if(n==1) return 1;
        double lo=0,hi=1,p=0;
        while(hi-lo>0.0001) {
            p=(lo+hi)/2;
            double weight=n*a*Math.Pow(1-a,n-1), score=e*weight*(early?p:1), div=1-p;
            for(int c=2;c<=n;c++){
                weight *= (n-c+1)*a/(c*(1-a));
                div*=1-p;
                score+=weight*(1-c*p)/(c*div);
            }
            if(score>0)lo=p;else hi=p;
        }
        return p;
    }

    // Online posterior variant of DELTA+. State 0 is retained until CE.
    // Use all n potential senders in BT. Cached feedback paths cannot use actual membership.
    class Belief {
        public double[] w;
        public double p;
        public Belief[] child=new Belief[3];
        public Belief(double[] weights,bool ce) {
            w=weights;
            double sum=0;
            for(int i=0;i<w.Length;i++) sum+=w[i];
            if(sum<=0)throw new Exception("empty likelihood");
            for(int i=0;i<w.Length;i++)w[i]/=sum;
            if(ce){p=1;return;}
            double lo=0,hi=1;
            while(hi-lo>1e-4){
                p=(lo+hi)/2;
                double score=w[1],div=1-p;
                for(int j=2;j<w.Length;j++){div*=1-p;score+=w[j]*(1-j*p)/(j*div);}
                if(score>0)lo=p;else hi=p;
            }
        }
        public Belief Step(int outcome,int depth){
            if(child[outcome]!=null)return child[outcome];
            double[] next=new double[w.Length];
            double power=1;
            for(int j=1;j<w.Length;j++){
                double ack=j*p*(1-err)*power;
                power*=1-p;
                if(outcome==1)next[j-1]=w[j]*ack;
                else next[j]=w[j]*(outcome==0?power:Math.Max(0,1-power-ack));
            }
            Belief b=new Belief(next,outcome==1);
            if(depth<7)child[outcome]=b;
            return b;
        }
    }
    static double err;
    static Belief Prior(int n,double a) {
        double[] weights=new double[n+1];
        double v=Math.Pow(1-a,n);
        for(int j=1;j<=n;j++){v*=(n-j+1)*a/(j*(1-a));weights[j]=v*(j==1?err:1);}
        return new Belief(weights,false);
    }
    static long Gap(ref Stream rng,double inv){
        return inv==0 ? long.MaxValue/2 : (long)(Math.Log(1-rng.U())*inv);
    }
    static int NextID(ulong candidates,int i){
        while((candidates&(1UL<<i))==0)i++;
        return i;
    }
    static void Run(string[] a) {
        string m=a[0];
        int n=int.Parse(a[1]), k=int.Parse(a[3]), T=int.Parse(a[6]), warm=int.Parse(a[8]);
        double rho=double.Parse(a[2]), p1=double.Parse(a[4]), p2=double.Parse(a[5]), e=double.Parse(a[9]);
        ulong seed=ulong.Parse(a[7]);
        bool early=true;
        err=e;
        double alpha=double.Parse(a[10]),coverage=double.Parse(a[11]),bad=double.Parse(a[14]);
        int H=int.Parse(a[12]),W=int.Parse(a[13]),G=n/5;
        string scenario=a[15];
        int delayMax=int.Parse(a[16]), swaps=int.Parse(a[17]);
        bool rrAlarm=m=="ARR", poll=m=="POLL";
        bool switching=m=="OLD" || m=="POOL" || m=="RANDOM_SWITCH";
        bool pooled=m=="POOL";
        if(switching)m=m=="RANDOM_SWITCH"?"DELTA":"BI";
        if(poll)m="DELTA";
        if(rrAlarm)m="RR";
        int startup=warm==0?0:99;
        int firstValidation=-1,firstGate=-1,firstScan=-1,pollSlots=0;
        int[] bins=new int[5];
        int[] segments=new int[(T+9999)/10000];
        var selector=new Selector(n,pooled);
        ulong signature=0;
        var jitter=new Random((int)seed+45000);
        var migrate=new Random((int)seed+77000);
        ulong[] pipeline=new ulong[delayMax+1];
        bool trace=false, plus=m=="PLUS";
        bool replay=m=="REPLAY" || m=="BLIND";
        bool local=m=="HYBRID" || m=="DIRECT";
        if(m=="DIRECT"){m="HYBRID";H=1;}
        if(m=="LEGACY")m="HYBRID";
        int[] members=new int[n];
        int length=n;
        bool freeze=m=="FREEZE";
        if(freeze)m="HYBRID";
        bool learn=m=="LEARN" || m=="FORCE" || m=="HYBRID" || replay;
        bool force=m=="FORCE", useBisect=m=="BI" || m=="HYBRID" || m=="FIXED_BI" || replay;
        if(m=="FIXED_BI")m="FULL";
        Feedback learner=learn ? new Feedback(n,m=="BLIND") : null;
        if(learn)m="FULL";
        if(m=="BI")m="DELTA";
        int lo=0,hi=0,mid=0,offset=0;
        ulong seen=0, initial=0;
        long before=0,after=0,earlyAfter=0;
        int checkedRounds=0;
        bool scan=m=="FULL"||m=="SPLIT"||m=="GATE"||m=="SCAN";
        bool gate=m=="FULL"||m=="GATE", split=m=="FULL"||m=="SPLIT";
        if(plus||scan)m="DELTA";
        if(n%5!=0||G<2||coverage<=0||coverage>1||alpha<0||alpha>1||W<1||H<1)throw new ArgumentException();
        int mode=Array.IndexOf(new string[]{"RR","MAF","ZW","LZW","GZW","DELTA"},m);
        if(n<2||n>MaxN||mode<0||T<=0||warm<0||rho<=0||rho>=n||e<0||e>=1||(mode==5&&k<=n)) throw new ArgumentException();
        Stream input=new Stream(seed*3+1), air=new Stream(seed*3+2), choice=new Stream(seed*3+3);
        // Independent Bernoulli opportunities, skipping runs of zeros over (t,i).
        double q=alpha*rho/n/coverage, bg=(rho/n-alpha*rho/n)/(1-alpha*rho/n);
        if(q>=1)throw new ArgumentException();
        Stream region=new Stream(seed*17+900001), hits=new Stream(seed*17+900002),perm=new Stream(seed*17+900003);
        double inv=bg<=0?0:1/Math.Log(1-bg), R=q==0?0:1/Math.Log(1-q);
        long next=Gap(ref input,inv), shock=Gap(ref region,R);
        int[] map=new int[n],areas=new int[G];
        ulong[] colors=new ulong[5];
        for(int i=0;i<n;i++)map[i]=i;
        // Disjoint swaps across both zone and local index for the map-error test.
        int wrong=(int)Math.Round(n*bad/2);
        if(wrong>0){
            for(int i=0;i<wrong;i++){
                int x,y;
                do{x=(int)(perm.U()*n);y=(int)(perm.U()*n);}
                while(map[x]!=x||map[y]!=y||x/5==y/5||x%5==y%5);
                map[x]=y;map[y]=x;
            }
        }
        // Randomize the physical layout so sequential IDs carry no location information.
        Random topology=new Random((int)seed+840331);
        int[] layout=new int[n], newLayout=new int[n], originalMap=(int[])map.Clone();
        for(int i=0;i<n;i++){
            int j=topology.Next(i+1);
            layout[i]=layout[j]; layout[j]=i;
            j=topology.Next(i+1);
            newLayout[i]=newLayout[j]; newLayout[j]=i;
        }
        if(scenario=="reference")for(int i=0;i<n;i++)layout[i]=i;
        if(scenario!="unknown")for(int i=0;i<n;i++)map[layout[i]]=originalMap[i];
        // Learners are denied even the original layout. No scans before activation.
        if(learn)for(int i=0;i<n;i++)map[i]=i;
        for(int i=0;i<n;i++)colors[map[i]%5]|=1UL<<i;
        bool[] window=new bool[W];
        int pos=0,hist=0,fail=0,rotation=0,cursor=0,failed=0,current=0;
        bool allow=false,zw=false,used=false;
        ulong candidates=0;
        Belief[] roots=new Belief[k+2];
        Belief belief=null;
        long activations=0,scans=0,splits=0,idSlots=0,crSlots=0,ceSlots=0,btSlots=0,zwSlots=0,ageSum=0,totalAge=0;
        long[] duration=new long[6], rounds=new long[6],late=new long[n];
        int size=0,began=-1;
        int[] delay=new int[10001];
        int served=0;

        int[] born=new int[n], stamp=new int[n], psi=new int[n];
        double[] table=new double[2*k+10];
        ulong active=0, group=0, b1=0,b2=0,b3=0,b4=0,b5=0,b6=0;
        int phase=0, width=1, index=0, rr=0;
        long v0=0,v5=0,v1=0,v6=0,collision=0,ack=0,admit=0,attempt=0,empty=0,old=0;
        double prob=0;
        for(int t=0;t<T+warm;t++){
            if(t==warm)old=Count(active);
            if(t==warm+T/2 && scenario=="drift")layout=newLayout;
            if(swaps>0 && t>warm && (t-warm)%20000==0){
                bool[] moved=new bool[n];
                for(int pair=0;pair<swaps;pair++){
                    int x,y;
                    do{x=migrate.Next(n);y=migrate.Next(n);}
                    while(moved[x]||moved[y]||x/5==y/5);
                    moved[x]=moved[y]=true;
                    int temp=layout[x];layout[x]=layout[y];layout[y]=temp;
                }
            }
            long start=(long)t*n;
            // fcb4a3a: age increments BEFORE arrival. New arrivals have theta=0.
            long end=start+(early?n:0);
            ulong arrivals=0;
            while(next<end){
                arrivals|=1UL<<(int)(next-start);
                next+=1+Gap(ref input,inv);
            }
            while(shock<(long)(t+1)*G){
                int z=(int)(shock-(long)t*G);
                for(int l=z*5;l<z*5+5;l++)if(hits.U()<coverage){
                    int lag=delayMax==0?0:jitter.Next(delayMax+1);
                    pipeline[(t+lag)%pipeline.Length]|=1UL<<layout[l];
                }
                shock+=1+Gap(ref region,R);
            }
            arrivals|=pipeline[t%pipeline.Length];
            pipeline[t%pipeline.Length]=0;
            if(t>=warm)activations+=Count(arrivals);
            ageSum+=Count(active);
            for(ulong x=arrivals&~active;x!=0;x&=x-1){
                int i=Count(First(x)-1);
                if(t>=warm)admit++;
                active|=1UL<<i;
                born[i]=t;
            }
            int prev=phase;
            bool isZW=false;
            ulong tx=0, eligible=early?active&b1:active;
            double u=air.U();
            signature=unchecked(signature*1000003UL+arrivals+(ulong)(u*4294967296.0));
            bool polling=switching && selector.Polling;
            int owner=(t+1)%n;
            if(polling || rrAlarm)tx=active&(1UL<<owner);
            else if(mode==0){rr=(rr+1)%n;tx=1UL<<rr;}
            else if(mode==1){
                // The least recently served ID stays at the head until ACK.
                tx=1UL<<index;
            }
            else if(mode==2)tx=Draw(eligible,p1,ref choice);
            else if(mode==3)tx=Draw(eligible&~group,p1,ref choice)|Draw(group,p2,ref choice);
            else if(mode==4)tx=Draw(eligible,phase==0?p1:p2,ref choice);
            else if(t<startup) {
                // Same hot start as the public MATLAB source.
                tx=Draw((1UL<<n)-1,1.0/n,ref choice);
                if((tx&(tx-1))!=0)tx=0;
            }
            else if(phase==4)tx=group&(1UL<<current);
            else if(phase==3)tx=group&colors[(rotation+cursor)%5];
            else if(phase==2 && poll)tx=group&(1UL<<(t%n));
            else if(phase==2 && useBisect){
                mid=(lo+hi)/2;
                for(int h=lo;h<=mid;h++)tx |= 1UL<<(length==n?(offset+h)%n:members[(offset+h)%length]);
                tx &= group;
            }
            else if(phase==2)tx=Draw(group,plus?belief.p:prob,ref choice);
            else if(phase==1)tx=group;
            else {
                int sum=0, mx=0;
                for(int i=0;i<n;i++){
                    int v=t-stamp[i]; psi[i]=v; sum+=v;
                    if(v>mx)mx=v;
                }
                isZW=mx==1;
                if(mx==1)tx=active;
                else for(ulong x=eligible;x!=0;x&=x-1){
                    int i=Count(First(x)-1);
                    int age=t-born[i]+(early?0:1), exponent=0;
                    for(int j=0;j<n;j++) if(j!=i && psi[j]>=age)exponent+=psi[j]-age+1;
                    // Mathematically strict inequality in Eq. (4).
                    if(exponent<k)tx|=First(x);
                }
                if(sum<=k){
                    width=mx==1?1:k/n;
                    for(int i=0;i<n;i++)stamp[i]=t;
                } else {
                    int cap=mx,removed=0;
                    do{
                        cap--;removed=0;
                        for(int i=0;i<n;i++) if(psi[i]>cap)removed+=psi[i]-cap;
                    }while(removed<k);
                    width=mx-cap;
                    for(int i=0;i<n;i++) if(psi[i]>cap+1)stamp[i]=t-cap-1;
                }
            }
            bool multi=(tx&(tx-1))!=0, success=tx!=0&&!multi&&u>=e;
            int id=success?Count(tx-1):-1;
            bool nack=tx!=0&&!success;
            if(success){
                if((active&tx)!=0){
                    int d=t-born[id];
                    ageSum-=d;
                    if(t>=warm){ack++;if(born[id]>=warm){served++;delay[Math.Min(10000,d)]++;}}
                }
                active&=~tx;group&=~tx;
                if(mode==1)index=(index+1)%n;
                if(mode==4)phase=0;
                if(mode==5){
                    stamp[id]=t;
                    if(prev>0){
                        seen |= 1UL<<id;
                        if(!learn)areas[map[id]/5]++;
                    }
                }
            }
            if(nack&&mode==3)group|=tx;
            if(nack&&mode==4)phase=2;
            if(polling){
                if(phase!=0 || group!=0)throw new Exception("unsafe switch");
                if(!nack)stamp[owner]=t;
                if(t>=warm)pollSlots++;
            }
            if(mode==5&&t>=startup&&!polling){
                if(t>=warm){
                    if(prev==1)ceSlots++;
                    if(prev==2)crSlots++;
                    if(prev==4)idSlots++;
                    if(prev==0){if(isZW)zwSlots++;else btSlots++;}
                }
                if(prev==0 && nack){
                    // Freeze membership locally. size is instrumentation only.
                    seen=0;initial=tx; // Initial mask used only for post-round audit
                    length=n;group=tx;began=t;size=Math.Min(5,Count(tx));zw=isZW;
                    rotation=(t+1)%5;fail=0;allow=learn ? learner.Enabled : scan&&(!gate||hist>0);
                    if(replay)H=learner.Threshold(zw);
                    used=false;
                    Array.Clear(areas,0,G);
                    if(plus){
                        if(roots[width]==null)roots[width]=Prior(n,1-Math.Pow(1-rho/n,width));
                        belief=roots[width];
                    }
                }
                if(prev==4){
                    if(!nack){
                        candidates&=~(1UL<<current);
                        if(candidates==0)phase=0;
                        else current=NextID(candidates,current+1);
                    }
                } else if(prev==3){
                    if(nack)failed|=1<<((rotation+cursor)%5);
                    if(++cursor==5){
                        if(failed==0)phase=0;
                        else if(split&&(failed&(failed-1))!=0){
                            candidates=0;
                            for(int l=0;l<5;l++)if((failed&(1<<l))!=0)candidates|=colors[l];
                            current=NextID(candidates,0);
                            phase=4;
                            if(t>=warm)splits++;
                        } else {
                            if(local){
                                ulong mask=colors[NextID((ulong)failed,0)];
                                length=0;
                                for(int i=0;i<n;i++)if((mask&(1UL<<i))!=0)members[length++]=i;
                                if(length!=G || (group&~mask)!=0)throw new Exception("invalid local group");
                            }
                            phase=2;
                        }
                    }
                } else {
                    if(plus&&prev>0&&(prev==2||nack))
                        belief=belief.Step(success?1:(nack?2:0),t-began);
                    if(nack){
                        fail++;phase=2;
                        if(allow&&!used&&fail>=H){
                            phase=3;cursor=failed=0;used=true;
                        if(t>=warm)scans++;
                        if(firstScan<0)firstScan=t+1;
                        }
                    } else if(prev==2&&success)phase=1;
                    else if(prev==1)phase=0;
                }
                if(useBisect && phase==2){
                    if(prev!=2){lo=0;hi=length-1;offset=(t+1)%length;}
                    else if(nack)hi=mid;
                    else lo=mid+1;
                    if(lo>hi)throw new Exception("invalid bisect range");
                }
                if(phase==2 && prev!=2 && !plus && !useBisect){
                    int j=2*width+(prev==1?1:0);
                    if(table[j]==0)table[j]=Probability(n-(prev==1?1:0),1-Math.Pow(1-rho/n,width),e,true);
                    prob=table[j];
                }
                if(prev!=0&&phase==0){
                    if(group!=0)throw new Exception("premature exit");
                    if(initial!=seen)throw new Exception("ACK reconstruction failed");
                    checkedRounds++;
                    if(e==0 && useBisect){
                        int durationCheck;
                        Replay.Score(n,seen,began,colors,allow?H:0,out durationCheck,local);
                        if(durationCheck!=t-began)throw new Exception("replay duration mismatch");
                    }
                    if(learn && (!freeze || t<warm+T/2))
                        learner.Finish(seen,colors,force,replay,zw,began);
                    if(learn && learner.Validations>0 && firstValidation<0)firstValidation=t+1;
                    if(learn && learner.Enabled && firstGate<0)firstGate=t+1;
                    if(began>=warm){duration[size]+=t-began;rounds[size]++;}
                    if(zw && !learn){
                        if(window[pos])hist--;
                        window[pos]=false;
                        for(int z=0;z<G;z++)if(areas[z]>=3)window[pos]=true;
                        if(window[pos])hist++;
                        pos=(pos+1)%W;
                    }
                }
            }
            if(switching && t>=startup)selector.Step(tx==0,phase==0);
            if(t>=warm){
                totalAge+=ageSum;
                int elapsed=t-warm;
                segments[elapsed/10000]+=Count(active&b1&b2&b3&b4&b5&b6);
                bins[elapsed<10000?0:elapsed<20000?1:elapsed<50000?2:elapsed<100000?3:4]+=Count(active&b1&b2&b3&b4&b5&b6);
                v0+=Count(early?active&b1:active);v1+=Count(active&b1);
                ulong stale=active&b1&b2&b3&b4&b5;
                v5+=Count(early?stale&b6:stale);v6+=Count(stale&b6);
                for(ulong x=stale&b6;x!=0;x&=x-1)late[Count(First(x)-1)]++;
                if(t<warm+T/2)before+=Count(stale&b6);
                else {
                    after+=Count(stale&b6);
                    if(t<warm+T/2+10000)earlyAfter+=Count(stale&b6);
                }
                if(multi)collision++;
                if(tx==0)empty++;
                attempt+=Count(tx);
            }
            if(trace && t>=warm)Console.WriteLine("T,{0},{1},{2},{3},{4},{5},{6},{7},{8},{9}",t-warm,arrivals,active,tx,prev==0?(isZW?0:5):prev,nack?-2:id,Count(active&b1&b2&b3&b4&b5&b6),hist,group,ageSum);
            b6=b5;b5=b4;b4=b3;b3=b2;b2=b1;b1=active;
        }
        if(old+admit-ack!=Count(active)||v5>v0)throw new Exception("bad counts");
        int pct=0,acc=0;while(pct<10000&&(acc+=delay[pct])<Math.Ceiling(.95*served))pct++;
        long peak=0,sumLate=0;
        foreach(long x in late){peak=Math.Max(peak,x);sumLate+=x;}
        if(sumLate!=v5||ageSum<0||totalAge<v0)throw new Exception("age invariant");
        if(before+after!=v5)throw new Exception("split totals");
        long[] stats={before,after,earlyAfter,checkedRounds,learn?learner.Opens:0,learn?learner.Validations:0,v0,v5,collision,ack,admit,attempt,empty,activations,scans,splits,idSlots,crSlots,ceSlots,btSlots,zwSlots,totalAge,pct,peak,served,Count(active),old};
        long[] extra={pollSlots,firstValidation,firstGate,firstScan,unchecked((long)signature)};
        Console.WriteLine(String.Join(",",stats)+","+String.Join(",",extra)+","+String.Join(",",bins)+","+String.Join(",",segments));
    }
    static void Main(){
        System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
        string line;while((line=Console.ReadLine())!=null){
            try {Run(line.Trim().Split(' '));}
            catch(Exception ex){ Console.Error.WriteLine(ex.GetType().Name+" "+ex.Message+" "+line);Environment.Exit(1); }
        }
    }
}

