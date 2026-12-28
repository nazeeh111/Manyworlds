// Independent fresh v3 reference. Each pass reads all surviving spans and logs.
// Forward pair tests delete masks. Reverse tests keep only those same masks.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>
using I = int64_t;

extern "C" I dual_replay(int n,int c,int k,const I* cuts,const int* table,
                         const int* si,const I* spans,const int* li,const int* logs,
                         int* forward,int* reverse) {
    I visits=0;
    std::vector<std::vector<int>> pools(3*c);
    std::vector<I> elapsed(c);
    std::vector<int> error(c+1),level(c),bin(c);
    auto infer=[&](int i,int j,bool keep,int*& out){
        for(auto& p:pools)p.clear();
        for(int q=0;q<n;q++){
            if((q==i || q==j)!=keep)continue;
            ++visits;
            std::fill(elapsed.begin(),elapsed.end(),-1);
            std::fill(error.begin(),error.end(),0);
            std::fill(level.begin(),level.end(),0);
            for(int a=si[q];a<si[q+1];a++){
                auto t=spans+4*a;
                if(t[0]>=0 && t[0]<=c){
                    int s=int(t[0]);
                    if(t[3]==2)error[s]=1;
                    if(s<c)elapsed[s]=std::max(elapsed[s],t[2]-t[1]);
                }
            }
            for(int a=li[q];a<li[q+1];a++){
                int s=logs[2*a],z=logs[2*a+1];
                if(s>=0 && s<c)level[s]=std::max(level[s],int(z>=13)+int(z>=17));
            }
            for(int s=0;s<c;s++){
                bin[s]=0;
                for(int p=0;p<23;p++) if(elapsed[s]>=cuts[23*s+p]) bin[s]++;
            }
            int high=0,winner=-1,h=0;
            for(int s=0;s<c;s++){
                if(elapsed[s]<0) continue;
                int peer=0,alarm=0;
                for(int t=0;t<c;t++) if(s!=t && elapsed[t]>=0) {
                    peer=std::max(peer,bin[t]/3);
                    if(level[t] || error[t])alarm=1;
                }
                int code=8*bin[s]+peer;
                code=code*2+error[s];
                code=code*3+level[s];
                code=code*2+alarm;
                code=code*2+error[c];
                int value=table[1+code];
                if(value>high){
                    winner=s;
                    high=value;
                    h=error[s]?2:level[s];
                }else if(value==high){
                    winner=-1;
                }
            }
            if(winner>=0 && high>0)pools[winner*3+h].push_back(high);
        }
        for(int s=0;s<c;s++){
            int score=0;
            for(int t=0;t<3;t++){
                auto& p=pools[3*s+t];
                std::sort(p.rbegin(),p.rend());
                int total=0;
                for(int a=0;a<k && a<int(p.size());a++) total+=p[a];
                score=std::max(score,total);
            }
            *out++=score;
        }
    };
    auto both=[&](int i,int j){infer(i,j,false,forward);infer(i,j,true,reverse);};
    both(-1,-1);
    for(int i=0;i<n;i++)both(i,-1);
    for(int i=0;i<n;i++)for(int j=i+1;j<n;j++)both(i,j);
    return visits;
}
