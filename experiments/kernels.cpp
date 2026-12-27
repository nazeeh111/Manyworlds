// Pair audit and optimized batched-inference comparator. Identical input,
// integer arithmetic and top-r preprocessing. No Python in timed inner loops.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <numeric>
#include <vector>
using std::vector;
using std::max;
using std::min;

struct Column {
    int base=0, floor=0, boundary=0;
    vector<int> loss;
    vector<int> inside;
};

struct Plan {
    int n, C, w=0;
    vector<Column> p;
    Plan(const int *rows,int n,int C,int r): n(n),C(C),p(C) {
        vector<int> order(n);
        for(int c=0;c<C;++c) {
            std::iota(order.begin(),order.end(),0);
            auto val=[&](int i){return rows[i*C+c];};
            std::partial_sort(order.begin(),order.begin()+min(n,r+2),order.end(),
                [&](int i,int j){return val(i)>val(j);});
            auto at=[&](int i){return i<n ? val(order[i]) : 0;};
            auto &a=p[c];
            a.loss.assign(n,0); a.inside.assign(n,0);
            for(int j=0;j<min(n,r);++j) {
                a.base+=at(j);
                a.floor+=at(j+2);
                a.loss[order[j]]=at(j)-at(r);
            }
            for(int j=0;j<min(n,r+1);++j) a.inside[order[j]]=1;
            a.boundary=at(r)-at(r+1);
            if(a.base>p[w].base) w=c;
        }
    }
    inline int single(int c,int i) const { return p[c].base-p[c].loss[i]; }
    inline int pair(int c,int i,int j) const {
        const auto &a=p[c];
        return a.base-a.loss[i]-a.loss[j]-a.boundary*(a.inside[i]&a.inside[j]);
    }
    // Output is row-major [empty, singles, lexicographic pairs] x services.
    void worlds(int *out) const {
        for(int c=0;c<C;c++) *out++=p[c].base;
        for(int i=0;i<n;i++) for(int c=0;c<C;c++) *out++=single(c,i);
        for(int i=0;i<n;i++) for(int j=i+1;j<n;j++)
            for(int c=0;c<C;c++) *out++=pair(c,i,j);
    }
    // Early-exit enumerator. Compare margins directly. A single reversal
    // terminates the layer. This is cheaper than materializing all vectors.
    int enumerate(bool gated) const {
        for(int c=0;c<C;c++) if(c!=w) {
            int target=p[w].base-p[c].base+(c>w);
            if(gated && p[w].floor>=p[c].base+(c<w)) continue;
            for(int i=0;i<n;i++)
                if(p[w].loss[i]-p[c].loss[i]>=target) return 1;
        }
        vector<int> diff(n);
        for(int c=0;c<C;c++) if(c!=w) {
            const auto &a=p[w]; const auto &b=p[c];
            if(gated && a.floor>=b.base+(c<w)) continue;
            int target=a.base-b.base+(c>w);
            for(int i=0;i<n;i++) diff[i]=a.loss[i]-b.loss[i];
            for(int i=0;i<n;i++) {
                int d=target-diff[i],x=a.boundary*a.inside[i],y=b.boundary*b.inside[i];
                for(int j=i+1;j<n;j++)
                    if(diff[j]+x*a.inside[j]-y*b.inside[j]>=d) return 2;
            }
        }
        return 3;
    }
    // Four interaction groups per rival. The two largest singleton losses
    // in each group suffice for every pair, including same-group pairs.
    int signatures(bool gated) const {
        int best=3;
        for(int c=0;c<C;c++) if(c!=w) {
            const auto &a=p[w]; const auto &b=p[c];
            if(gated && a.floor>=b.base+(c<w)) continue;
            int target=a.base-b.base+(c>w);
            int first[4]={-999999,-999999,-999999,-999999};
            int second[4]={-999999,-999999,-999999,-999999};
            for(int i=0;i<n;i++) {
                int delta=a.loss[i]-b.loss[i];
                if(delta>=target) return 1;
                int type=2*a.inside[i]+b.inside[i];
                second[type]=max(second[type],min(first[type],delta));
                first[type]=max(first[type],delta);
            }
            for(int i=0;i<4;i++) for(int j=i;j<4;j++) {
                int correction=((i&j&2)?a.boundary:0)-((i&j&1)?b.boundary:0);
                if(first[i]+(i==j?second[j]:first[j])+correction>=target) best=2;
            }
        }
        return best;
    }
    int batched(int *buf) const {
        // Class-major, contiguous, vectorizable margins across all masks.
        int smallest=3;
        for(int c=0;c<C;c++) if(c!=w) {
            const auto &a=p[w]; const auto &b=p[c];
            int target=a.base-b.base+(c>w);
            int *diff=buf,*out=buf+n;
            for(int i=0;i<n;i++) diff[i]=a.loss[i]-b.loss[i];
            if(n && *std::max_element(diff,diff+n)>=target) smallest=1;
            for(int i=0;i<n;i++) {
                int x=a.boundary*a.inside[i],y=b.boundary*b.inside[i];
                for(int j=i+1;j<n;j++)
                    *out++=diff[i]+diff[j]+x*a.inside[j]-y*b.inside[j];
            }
            if(n>=2 && *std::max_element(buf+n,out)>=target) smallest=min(smallest,2);
        }
        return smallest;
    }
};

extern "C" void mw_worlds(const int *x,int n,int c,int r,int *out) {
    Plan(x,n,c,r).worlds(out);
}
extern "C" int mw_bench(const int *x,int n,int c,int r,int mode,int reps,int *answer,double *ns) {
    using clock=std::chrono::steady_clock;
    vector<int> scratch(n+n*(n-1)/2+1);
    int acc=0;
    auto start=clock::now();
    for(int k=0;k<reps;k++) {
        Plan d(x,n,c,r);
        int value=mode==0 ? d.batched(scratch.data()) :
                  mode==1 ? d.enumerate(false) :
                  mode==2 ? d.signatures(false) :
                  mode==3 ? d.enumerate(true) : d.signatures(true);
        acc+=value; *answer=value;
    }
    *ns=std::chrono::duration<double,std::nano>(clock::now()-start).count()/reps;
    return acc;
}
