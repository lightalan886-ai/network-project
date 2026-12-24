using System.Collections.Generic;
class Selector {
    readonly int n;
    readonly bool pooled;
    readonly Queue<int> samples=new Queue<int>();
    int idle,slot,frameIdle,streak;
    public bool Polling {get;private set;}
    public Selector(int count,bool pool){n=count;pooled=pool;}
    void Switch(){
        Polling=!Polling;
        samples.Clear();
        idle=slot=frameIdle=streak=0;
    }
    void Add(int value,int limit){
        samples.Enqueue(value);
        idle+=value;
        if(samples.Count>limit)idle-=samples.Dequeue();
    }
    public void Step(bool silent,bool safe){
        if(!Polling){
            Add(silent?1:0,64);
            if(samples.Count==64 && idle<16 && safe)Switch();
            return;
        }
        if(silent)frameIdle++;
        if(++slot<n)return;
        streak=8*frameIdle>=5*n?streak+1:0;
        Add(frameIdle,16);
        slot=frameIdle=0;
        if(pooled ? samples.Count==16 && 128*idle>=70*16*n : streak>=2)Switch();
    }
}
