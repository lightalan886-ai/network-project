using System;
using System.Collections.Generic;

// The only observation is the ACK ID set from a completed ZW failure round.
// All nodes use the same fixed seed for tie breaking, independent of topology.
sealed class Feedback {
    const int Columns=5, Block=128, Training=2*Block;
    readonly int n;
    readonly Random tie = new Random(2791);
    readonly Queue<ulong> history = new Queue<ulong>();
    readonly int[,] weight;
    int[] proposal;
    int completed;
    double excess, variance;
    public bool Enabled {get;private set;}
    public int Validations, Opens;
    readonly long[,] costByMode=new long[2,3];
    readonly int[] policy=new int[2];
    public int Threshold(bool zw){
        int h=policy[zw?0:1];
        return h==0 ? int.MaxValue : h;
    }
    ulong[] pendingColumns;
    readonly bool blind;
    public Feedback(int nodes,bool noLearning) {
        blind=noLearning;
        n=nodes;
        weight=new int[n,n];
    }
    // Under a uniformly random balanced assignment, given k frozen nodes,
    // each new node must land outside all previously used columns.
    void Validate(ulong ids){
        int occupied=0, k=0;
        bool unique=true;
        double expected=1;
        for(int i=0;i<n;i++){
            if((ids & (1UL<<i))==0)continue;
            int bit=1<<proposal[i];
            if((occupied & bit)!=0)unique=false;
            occupied |= bit;
            if(k>=Columns)return;
            expected *= (double)(n-k*(n/Columns))/(n-k);
            k++;
        }
        if(k>=2){
            excess += (unique?1:0)-expected;
            variance += expected*(1-expected);
        }
    }
    void Change(ulong set, int delta){
        for(int i=0;i<n;i++)if((set&(1UL<<i))!=0)
            for(int j=0;j<i;j++)if((set&(1UL<<j))!=0){
                weight[i,j]+=delta;
                weight[j,i]+=delta;
            }
    }
    // Balanced local search. A swap preserves the number of nodes per column.
    int[] Fit(){
        if(blind){
            int[] fixedLabels=new int[n];
            for(int i=0;i<n;i++)fixedLabels[i]=i%Columns;
            return fixedLabels;
        }
        int best=int.MaxValue;
        int[] chosen=null;
        for(int trial=0;trial<4;trial++){
            int[] label=new int[n];
            for(int i=0;i<n;i++){
                int j=tie.Next(i+1);
                label[i]=label[j];
                label[j]=i%Columns;
            }
            int[,] cost=new int[n,Columns];
            for(int i=0;i<n;i++)for(int j=0;j<n;j++)
                cost[i,label[j]]+=weight[i,j];
            for(int step=0;step<2*n;step++){
                int gain=0, left=-1, right=-1;
                for(int i=0;i<n;i++)for(int j=0;j<i;j++){
                    int a=label[i], b=label[j];
                    if(a==b)continue;
                    int saving=cost[i,a]+cost[j,b]-cost[i,b]-cost[j,a]+2*weight[i,j];
                    if(saving>gain){gain=saving;left=i;right=j;}
                }
                if(gain==0)break;
                int old=label[left], next=label[right];
                for(int i=0;i<n;i++){
                    cost[i,old]+=weight[i,right]-weight[i,left];
                    cost[i,next]+=weight[i,left]-weight[i,right];
                }
                label[left]=next;
                label[right]=old;
            }
            int score=0;
            for(int i=0;i<n;i++)score+=cost[i,label[i]];
            if(score<best){best=score;chosen=label;}
        }
        return chosen;
    }
    public void Finish(ulong ids, ulong[] activeColumns, bool force, bool replay, bool zw, int start){
        if(replay && pendingColumns!=null){
            for(int h=0;h<=2;h++){
                int duration;
                costByMode[zw?0:1,h]+=Replay.Score(n,ids,start,pendingColumns,h,out duration);
            }
        }
        if(!zw)return;
        if(proposal!=null)Validate(ids);
        Change(ids,1);
        history.Enqueue(ids);
        if(history.Count>Training)Change(history.Dequeue(),-1);
        completed++;
        if(completed<Training || completed%Block!=0)return;
        if(proposal!=null){
            Validations++;
            Enabled=force || (variance>0 && excess>3*Math.Sqrt(variance));
            if(replay){
                for(int mode=0;mode<2;mode++){
                    int chosen=costByMode[mode,1]<costByMode[mode,2]?1:2;
                    policy[mode]=100*costByMode[mode,chosen]<97*costByMode[mode,0] ? chosen : 0;
                }
                Array.Clear(costByMode,0,costByMode.Length);
                Enabled=policy[0]!=0 || policy[1]!=0;
            }
            if(Enabled){
                Opens++;
                Array.Clear(activeColumns,0,Columns);
                for(int i=0;i<n;i++)activeColumns[proposal[i]] |= 1UL<<i;
            }
        }
        excess=variance=0;
        proposal=Fit();
        pendingColumns=new ulong[Columns];
        for(int i=0;i<n;i++)pendingColumns[proposal[i]]|=1UL<<i;
    }
}
