// Exact through pairs. Each column is one top-r evidence channel.
// The dense and support-restricted batch baselines share the same plan.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <functional>
#include <utility>
#include <vector>
using std::max;
using std::min;
using std::vector;
using u64 = std::uint64_t;

namespace {
struct Channel {
    vector<std::pair<int,int>> prefix;
    int full=0, gap=0;
    u64 inside=0;
    std::array<int,64> loss{};
    int value(int j) const { return j<int(prefix.size()) ? prefix[j].first : 0; }
    void finish(int r) {
        int b=value(r);
        gap=b-value(r+1);
        for(int j=0;j<int(prefix.size()) && j<=r;++j) {
            auto [v,i]=prefix[j];
            inside|=u64(1)<<i;
            if(j<r) {
                full+=v;
                loss[i]=v-b;
            }
        }
    }
    int single(int i) const { return full-loss[i]; }
    int pair(int i,int j) const {
        return full-loss[i]-loss[j]-gap*int((inside>>i)&(inside>>j)&1);
    }
};

struct Plan {
    int n,classes,h,r,w=0;
    vector<Channel> cols;
    vector<int> base;
    Plan(const int *x,int n,int classes,int h,int r):n(n),classes(classes),h(h),r(r),
        cols(classes*h),base(classes,0) {
        for(int i=0;i<n;++i)
            for(int c=0;c<classes*h;++c) {
                int v=*x++;
                if(v) cols[c].prefix.emplace_back(v,i);
            }
        for(int k=0;k<classes*h;++k) {
            auto &a=cols[k];
            auto &p=a.prefix;
            std::partial_sort(p.begin(),p.begin()+min(int(p.size()),r+2),p.end(),
                std::greater<std::pair<int,int>>{});
            a.finish(r);
            base[k/h]=max(base[k/h],a.full);
        }
        w=int(std::max_element(base.begin(),base.end())-base.begin());
    }
    inline int column(int k,int i,int j) const {
        auto &a=cols[k];
        return i<0?a.full:j<0?a.single(i):a.pair(i,j);
    }
    int peak(int c,int i,int j) const {
        int k=c*h;
        for(int q=k+1;q<(c+1)*h;++q)
            if(column(q,i,j)>column(k,i,j)) k=q;
        return k;
    }
    inline int score(int c,int i,int j) const { return column(peak(c,i,j),i,j); }
    bool changed(int i,int j) const {
        int own=score(w,i,j);
        for(int c=0;c<classes;++c)
            if(c!=w && base[c]+(c<w)>own && score(c,i,j)+(c<w)>own) return true;
        return false;
    }
    void worlds(int *dest) const {
        for(int c=0;c<classes;++c) *dest++=base[c];
        for(int i=0;i<n;++i)
            for(int c=0;c<classes;++c) *dest++=score(c,i,-1);
        for(int i=0;i<n;++i) for(int j=i+1;j<n;++j)
            for(int c=0;c<classes;++c) *dest++=score(c,i,j);
    }
    int gate() const {
        int target=0;
        for(int c=0;c<classes;++c) if(c!=w) target=max(target,base[c]+(c<w));
        if(target==0 || n==0) return 3;
        int a=peak(w,-1,-1);
        if(cols[a].full==0) return 3;
        int i=cols[a].prefix.front().second;
        int b=peak(w,i,-1);
        if(cols[b].single(i)<target) return changed(i,-1)?1:0;
        if(n<2) return 3;
        // Only one channel per service can receive each trace's vote.
        int j=cols[b].prefix[a==b?1:0].second;
        if(cols[b].pair(i,j)>=target || score(w,i,j)>=target) return 3;
        return changed(i,j)?2:0;
    }
    int early() const {
        for(int i=0;i<n;++i) if(changed(i,-1)) return 1;
        for(int i=0;i<n;++i) for(int j=i+1;j<n;++j) if(changed(i,j)) return 2;
        return 3;
    }
    int branch() const {
        // Any successful extension touches the current winning support.
        const auto &active=cols[peak(w,-1,-1)].prefix;
        auto end=active.begin()+min(r,int(active.size()));
        for(auto p=active.begin();p!=end;++p) if(changed(p->second,-1)) return 1;
        u64 visited[64]={};
        for(auto p=active.begin();p!=end;++p) {
            int i=p->second;
            const auto &second=cols[peak(w,i,-1)].prefix;
            int left=r;
            for(auto [v,j]:second) {
                if(j==i) continue;
                if(!(visited[j]&(u64(1)<<i))) {
                    if(changed(i,j)) return 2;
                    visited[i]|=u64(1)<<j;
                }
                if(!--left) break;
            }
        }
        return 3;
    }
    int batch(bool restricted,int *buf) const {
        // Two contiguous score planes, one for the incumbent and one for
        // the best tie-adjusted challenger. No Python or re-encoding.
        u64 mask=0;
        if(restricted) {
            for(int k=w*h;k<(w+1)*h;++k) mask|=cols[k].inside;
        }
        int idx[64],m=0;
        for(int j=0;j<n;++j) if(!restricted || ((mask>>j)&1)) idx[m++]=j;
        int count=m*(m+1)/2;
        std::fill(buf,buf+2*count,0);
        int delta[64],head[64];
        for(int k=0;k<classes*h;++k) {
            const auto &a=cols[k];
            int value=a.full+(k/h<w);
            if(!value) continue;
            int *dst=buf+(k/h==w?0:count);
            for(int j=0;j<m;++j) {
                delta[j]=a.loss[idx[j]];
                head[j]=int((a.inside>>idx[j])&1);
                dst[j]=max(dst[j],value-delta[j]);
            }
            dst+=m;
            for(int i=0;i<m;++i) {
                const int remain=value-delta[i],edge=a.gap*head[i];
                for(int j=i+1;j<m;++j)
                    dst[j-i-1]=max(dst[j-i-1],remain-delta[j]-edge*head[j]);
                dst+=m-i-1;
            }
        }
        int single=0,pair=0;
        for(int j=0;j<m;++j) single|=buf[count+j]>buf[j];
        for(int j=m;j<count;++j) pair|=buf[count+j]>buf[j];
        return single?1:pair?2:3;
    }
};
}

extern "C" void mw2_worlds(const int *x,int n,int c,int h,int r,int *out) {
    Plan(x,n,c,h,r).worlds(out);
}

extern "C" int mw2_bench(const int *x,int n,int c,int h,int r,int mode,int reps,int *answer,double *ns) {
    vector<int> buf(n*(n+1)+1);
    int sum=0;
    auto start=std::chrono::steady_clock::now();
    for(int j=0;j<reps;++j) {
        Plan plan(x,n,c,h,r);
        int result=mode>=3?plan.gate():0;
        if(!result) {
            if(mode==0) result=plan.batch(false,buf.data());
            else if(mode==1 || mode==3) result=plan.batch(true,buf.data());
            else if(mode==2) result=plan.early();
            else result=plan.branch();
        }
        *answer=result;
        sum+=result;
    }
    *ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count()/reps;
    return sum;
}
