using System;

// Local counterfactual replay. Frozen set and start time are public after
// completion. Ignore subsequent erasures and new arrivals in the proxy only.
static class Replay {
    static bool Single(ulong x){return x!=0 && (x&(x-1))==0;}
    static void Serve(ref ulong waiting, ulong tx, int elapsed, ref int overdue){
        waiting &= ~tx;
        overdue += Math.Max(0,elapsed-6);
    }
    public static int Score(int n,ulong waiting,int start,ulong[] columns,int threshold,out int elapsed,bool local=false){
        int[] ids=null; int length=n;
        int overdue=0, failures=1;
        elapsed=0;
        bool scanned=false;
        while(true){
            if(!scanned && threshold>0 && failures>=threshold){
                scanned=true;
                int failed=0;
                ulong candidates=0;
                for(int j=0;j<5;j++){
                    elapsed++;
                    ulong subset=columns[(start+1+j)%5];
                    ulong tx=waiting & subset;
                    if(Single(tx))Serve(ref waiting,tx,elapsed,ref overdue);
                    else if(tx!=0){
                        candidates |= subset;
                        failed++;
                    }
                }
                if(failed==0)break;
                if(local && failed==1){
                    ids=new int[n]; length=0;
                    for(int i=0;i<n;i++)if((candidates&(1UL<<i))!=0)ids[length++]=i;
                }
                if(failed>=2){
                    for(int i=0;i<n;i++){
                        ulong bit=1UL<<i;
                        if((candidates&bit)==0)continue;
                        elapsed++;
                        if((waiting&bit)!=0)Serve(ref waiting,bit,elapsed,ref overdue);
                    }
                    break;
                }
            }
            int lo=0, hi=length-1;
            int offset=(start+elapsed+1)%length;
            while(true){
                if(lo>hi)throw new Exception("empty replay probe");
                int mid=(lo+hi)/2;
                ulong tx=0;
                for(int j=lo;j<=mid;j++)tx|=1UL<<(ids==null?(offset+j)%n:ids[(offset+j)%length]);
                tx &= waiting;
                elapsed++;
                if(tx==0)lo=mid+1;
                else if(Single(tx)){
                    Serve(ref waiting,tx,elapsed,ref overdue);
                    break;
                }else{
                    failures++;
                    hi=mid;
                    if(!scanned && threshold>0 && failures>=threshold)break;
                }
            }
            if(!scanned && threshold>0 && failures>=threshold)continue;
            elapsed++; // CE
            if(waiting==0)break;
            if(Single(waiting)){
                Serve(ref waiting,waiting,elapsed,ref overdue);
                break;
            }
            failures++;
        }
        if(waiting!=0)throw new Exception("incomplete replay");
        // Equivalent to overdue + 0.5 * duration, scaled to integers.
        return 2*overdue+elapsed;
    }
}
