// Query depth through 2, using exclusive owners. Separate dense and compact scans.
// Dense mode sees the exact same matrix incl. leading unsupported service as waves.cpp.
#include <algorithm>
#include <array>
#include <cstdint>

namespace {
struct Leaders {
    int head[7]{};
    void add(int x) {
        for(int j=0;j<7 && x;++j)
            if(x>head[j])std::swap(x,head[j]);
    }
    int sum() const {return head[0]+head[1]+head[2]+head[3]+head[4];}
    int need(int floor) const {
        int s=sum();
        if(s<floor) return 0;
        s+=head[5]-head[0];
        if(s<floor) return 1;
        return s+head[6]-head[1]<floor?2:3;
    }
};
__attribute__((noinline)) int classify(const int *input,int n,int compact) {
    Leaders pools[21]{};
    if(compact) {
        for(int j=0;j<n;++j){
            int v=input[j];
            if(v)pools[v>>6].add(v&63);
        }
    }else{
        for(int j=0;j<n;++j)for(int col=0;col<21;col++){
            int v=*input++;
            if(v)pools[col].add(v);
        }
    }
    int scores[7]{};
    int first=0;
    for(int s=1;s<=6;s++){
        for(int k=s*3;k<s*3+3;k++) scores[s]=std::max(scores[s],pools[k].sum());
        if(scores[s]>scores[first])first=s;
    }
    if(!first)return 3; // No possible label change. The caller handles no evidence separately.
    int danger=1;
    for(int s=1;s<=6;s++) if(s!=first) danger=std::max(danger,scores[s]+int(s<first));
    int cost=0;
    for(int k=first*3;k<first*3+3;k++)cost+=pools[k].need(danger);
    return std::min(3,cost);
}
}

extern "C" int mw3_owner(const int *input,int n,int compact,int reps){
    int total=0;
    for(int t=0;t<reps;t++){
        // Force each timing iteration to read input again.
        asm volatile("" ::: "memory");
        total+=classify(input,n,compact);
    }
    return total;
}
