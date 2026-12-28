// Exponential, independent checker for the fixed six-service, rank-five trial.
// For every assignment, form the union of lost positions anew. Collect each
// service's five strongest surviving votes per channel by insertion. No memoization.
#include <algorithm>
#include <cstdint>

extern "C" int check_groups(const int* data,const int* groups,const int* graph,
                        int root,int nodes,int* counts,int* route_counts,int* batch_counts) {
    if(root<0 || root>=7+nodes || nodes<0 || nodes>262144) return -1;
    for(int j=0;j<nodes;++j) {
        int i=graph[3*j],l=graph[3*j+1],h=graph[3*j+2];
        if(i<0 || i>=18 || l<0 || l>=7+j || h<0 || h>=7+j)return -1;
    }
    for(int i=0;i<48;i++)
        if(data[2*i]<0 || data[2*i]>=18 || data[2*i+1]<0 || data[2*i+1]>63)return -1;
    for(int mask=0;mask<(1<<18);++mask) {
        int top[18][5]={},sums[18]={};
        for(int i=0;i<48;i++){
            if(groups[i]&mask)continue;
            int k=data[2*i],value=data[2*i+1];
            if(value<=top[k][4])continue;
            sums[k]+=value-top[k][4];
            for(int j=0;j<5 && value;j++)if(value>top[k][j])std::swap(top[k][j],value);
        }
        int w=6,score=0;
        for(int j=0;j<18;j++)if(sums[j]>score){score=sums[j];w=j/3;}
        int p=root;
        while(p>=7){
            auto x=graph+3*(p-7);
            p=x[1+((mask>>x[0])&1)];
        }
        if(p!=w)return mask+1;
        int k=__builtin_popcount(unsigned(mask));
        ++counts[19*w+k];
        if((mask>>6)==0)++route_counts[7*w+k];
        if((mask&63)==0)++batch_counts[13*w+k];
    }
    return 0;
}
