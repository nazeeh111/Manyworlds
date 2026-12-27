// Independent reference for the published Nezha feature profile.
// One sparse record per (trace, service). The per-operation calibration
// is fixed upstream. This is a feature replay, not a raw CSV forward pass.
#include <algorithm>
#include <array>
#include <cstdint>
#include <functional>
#include <utility>
#include <vector>

using Vote = std::pair<int,int>;
using Pool = std::vector<Vote>;
using Service = std::array<Pool,3>;

static Vote ballot(const int *x,const int *baseline,const int *w) {
    int v[10];
    for(int j=0;j<10;++j) v[j]=std::max(0,x[j]-baseline[j]);
    v[8]*=16;
    v[9]*=16;
    int behavior=*std::max_element(v+4,v+10);
    int h=v[1]>v[0]?1:0;
    if(behavior>v[h]) h=2;
    int value=w[16];
    for(int j=0;j<10;++j) value+=w[j]*v[j];
    value+=w[10]*std::min(std::max(v[8],v[9]),*std::max_element(v+4,v+8));
    value+=w[11]*std::min(v[0],v[1])+w[12]*x[0]+w[13]*x[1]+16*(w[14]*x[10]+w[15]*x[13]);
    return {h,std::max(0,std::min(4095,value))};
}

extern "C" int64_t verify_transfer(int n,int classes,int count,const int *rows,
    const int *floors,const int *weights,const int *retain,int *totals) {
    std::vector<Service> full(classes),reduced(classes);
    for(int k=0;k<count;k++,rows+=16) {
        int i=rows[0],c=rows[1];
        auto [channel,value]=ballot(rows+2,floors+14*c,weights);
        if(value) {
            full[c][channel].emplace_back(value,i);
            if(retain[i]) reduced[c][channel].emplace_back(value,i);
        }
    }
    for(auto collection:{&full,&reduced})
        for(auto &service:*collection) for(auto &p:service)
            std::sort(p.begin(),p.end(),std::greater<Vote>{});

    int64_t worlds=0;
    auto infer=[&](int i,int j){
        auto score=[&](const Service &service) {
            int best=0;
            for(const Pool &p:service) {
                int taken=0,total=0;
                for(auto [v,id]:p) {
                    if(id==i || id==j) continue;
                    total+=v;
                    if(++taken==5) break;
                }
                best=std::max(best,total);
            }
            return best;
        };
        int w=0,highest=-1;
        for(int c=0;c<classes;c++) {
            int v=score(full[c]);
            if(v!=score(reduced[c])) return -1;
            if(!worlds) totals[2+c]=v;
            if(v>highest){w=c;highest=v;}
        }
        ++worlds;
        return w;
    };
    int base=infer(-1,-1);
    if(base<0) return -1;
    for(int i=0;i<n;++i) {
        int w=infer(i,-1);
        if(w<0) return -1;
        totals[0]+=int(w!=base);
        for(int j=i+1;j<n;++j) {
            w=infer(i,j);
            if(w<0) return -1;
            totals[1]+=int(w!=base);
        }
    }
    return worlds;
}
