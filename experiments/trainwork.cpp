// Internal training objective for six services, rank five and 48 observations.
// Count exactly the states visited by manyworlds/v3/count.py without evaluating
// any huge coefficients. This kernel is never a source of released proof claims.
#include <algorithm>
#include <bitset>
#include <cstdint>
#include <functional>
#include <numeric>
using std::bitset;

extern "C" int work_train(const int *features,const int *table,int n,int *stats) {
    if(n<1 || n>4096 || table[0]!=0) return -1;
    for(int i=1;i<=4608;i++) if(table[i]<0 || table[i]>63) return -1;
    for(int q=0;q<n;q++){
        int weight[18][48],len[18]={},score[6]={},after[18][3]={};
        int states=0,unions=0,active=0;
        for(int i=0;i<48;i++){
            int hi=0,t=-1;
            for(int j=0;j<6;j++){
                const int code=*features++;
                if(code<0 || code>4608) return -1;
                const int v=table[code];
                if(v>hi) {
                    hi=v;
                    const int low=(code-1)%24;
                    t=3*j+(low>=8?2:low>=4?1:0);
                } else if(v==hi) t=-1;
            }
            if(t>=0) {
                weight[t][len[t]++]=hi;
                active++;
            }
        }
        for(int j=0;j<6;j++){
            bitset<316> achievable(1);
            for(int h=j*3;h<j*3+3;h++){
                auto &a=weight[h];
                if(!len[h])continue;
                std::sort(a,a+len[h],std::greater<int>());
                bitset<316> live[6];
                live[0].set(0);
                for(int i=0;i<len[h];i++){
                    for(int b=std::min(i,4);b>=0;--b){
                        states+=int(live[b].count());
                        live[b+1]|=live[b]<<a[i];
                    }
                }
                for(int b=1;b<=5;b++)achievable|=live[b];
                for(int d=0;d<3;d++){
                    for(int k=d;k<std::min(d+5,len[h]);k++)after[h][d]+=a[k];
                }
                score[j]=std::max(score[j],after[h][0]);
            }
            unions+=int(achievable.count());
        }
        int w=int(std::max_element(score,score+6)-score);
        int cap=1;
        for(int j=0;j<6;j++)if(j!=w)cap=std::max(cap,score[j]+int(j<w));
        int cost=0;
        for(int h=3*w;h<3*w+3;h++){
            int d=0;
            while(d<3 && after[h][d]>=cap)d++;
            cost+=d;
        }
        *stats++=score[w]?w:-1;
        *stats++=int(score[w]>0 && cost>2);
        *stats++=states;
        *stats++=unions;
        *stats++=active;
    }
    return n;
}
