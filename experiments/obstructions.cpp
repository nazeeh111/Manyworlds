// Optional post-trial implementation. Learn a family of concrete failing
// completions while searching for a minimum-cost archive. C++17, 0..64 rows.
#include <algorithm>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

namespace {
using U = std::uint64_t;
using std::vector;
struct World {
    U gone;
    int leader,threshold;
};
struct Edge {
    U missing;
    int world;
};
struct Exhausted {};
int id(U x) {return __builtin_ctzll(x);}
U low(U x) {return x & (U(0)-x);}

struct Search {
    const int *rows;
    const U *bytes;
    int n,c,h,rank;
    U all,best,upper=0;
    U nodes=0,tests=0,limit;
    vector<vector<std::pair<int,U>>> order;
    vector<U> support,shared;
    vector<World> worlds;
    vector<Edge> edges;

    Search(const int *x,const U *price,int n,int c,int h,int r,int budget,U cap):
      rows(x),bytes(price),n(n),c(c),h(h),rank(r),
      all(n==64?~U(0):(U(1)<<n)-1),best(all),limit(cap),order(c*h),support(c),shared(c) {
        for(int i=0;i<n;++i) {
            upper+=bytes[i];
            U b=U(1)<<i;
            for(int j=0;j<c*h;++j) {
                int v=rows[i*c*h+j];
                if(v) {
                    order[j].emplace_back(v,b);
                    support[j/h]|=b;
                }
            }
        }
        for(auto &p:order) std::sort(p.rbegin(),p.rend());
        for(int j=0;j<c;++j) for(int k=0;k<c;++k)
            if(k!=j) shared[j]|=support[k]&support[j];

        // If an extension leaves the current winner's support alone, it
        // cannot introduce a violation. Visit every other extension.
        vector<U> layer{0};
        vector<int> scores(c);
        for(int depth=0;depth<=budget;++depth) {
            vector<U> later;
            for(U gone:layer) {
                for(int j=0;j<c;++j) scores[j]=value(j,all^gone);
                const int w=int(std::max_element(scores.begin(),scores.end())-scores.begin());
                int target=scores[w]>0;
                for(int j=0;j<c;++j) if(j!=w)
                    target=std::max(target,scores[j]+(j<w));
                worlds.push_back({gone,w,target});
                if(depth<budget) for(U a=support[w]&~gone;a;a-=low(a))
                    later.push_back(gone|low(a));
            }
            std::sort(later.begin(),later.end());
            later.erase(std::unique(later.begin(),later.end()),later.end());
            layer.swap(later);
        }
        std::stable_sort(worlds.begin(),worlds.end(),[](World a,World b){return a.threshold>b.threshold;});
    }

    int value(int service,U available) const {
        int bestScore=0;
        if(!(support[service]&available)) return 0;
        for(int j=service*h;j<(service+1)*h;++j) {
            int total=0,left=rank;
            for(auto [vote,bit]:order[j]) if(bit & available) {
                total+=vote;
                if(!--left) break;
            }
            bestScore=std::max(total,bestScore);
        }
        return bestScore;
    }

    bool violates(const World &d,U missing) {
        if(++tests>limit*256) throw Exhausted{};
        U present=all & ~(d.gone|missing);
        int own=value(d.leader,present);
        if(own>=d.threshold) return false;
        if(!own) return true;
        for(int j=0;j<c;++j) if(j!=d.leader && value(j,present)+(j<d.leader)>own) return true;
        return false;
    }

    int strength(U b,int w) const {
        int v=0;
        for(int j=0;j<h;++j) v+=rows[(id(b)*c+w)*h+j];
        return v;
    }

    Edge separate(U chosen) {
        for(int j=0;j<int(worlds.size());++j) {
            const auto &d=worlds[j];
            int w=d.leader;
            U missing=support[w]&~(chosen|d.gone);
            if(!missing || value(w,chosen&~d.gone)>=d.threshold) continue;
            // Restore all challenger-only traces. Omit all remaining
            // incumbent-only traces. Only shared votes need both settings.
            U both=missing&shared[w],restored=0;
            do {
                U e=missing^restored;
                if(violates(d,e)) {
                    // Shrinking is a speed heuristic. Recheck the complete
                    // score after every attempted restoration.
                    vector<U> options;
                    for(U a=e;a;a-=low(a)) options.push_back(low(a));
                    std::sort(options.begin(),options.end(),[&](U a,U b){
                        return std::make_pair(strength(a,w),a)<std::make_pair(strength(b,w),b);
                    });
                    for(U b:options) if(violates(d,e^b)) e^=b;
                    return {e,j};
                }
                restored=(restored-both)&both;
            } while(restored);
        }
        return {0,-1};
    }

    void visit(U chosen,U free,U spent) {
        if(spent>=upper)return;
        if(++nodes>limit)throw Exhausted{};
        U candidates=0,bound=spent,charged=0;
        int width=65,world=-1;
        // Only independently checkable edges contribute to pruning.
        for(auto edge:edges) if(!(edge.missing&chosen)) {
            U remaining=edge.missing&free;
            if(!remaining)return;
            int size=__builtin_popcountll(remaining);
            if(size<width) {
                candidates=remaining;
                width=size;
                world=edge.world;
            }
            if(!(remaining&charged)) {
                U price=std::numeric_limits<U>::max();
                for(U a=remaining;a;a-=low(a)) price=std::min(price,bytes[id(a)]);
                bound+=price;
                if(bound>=upper)return;
                charged|=remaining;
            }
        }
        if(!candidates) {
            Edge e=separate(chosen);
            if(!e.missing) {
                best=chosen;
                upper=spent;
                return;
            }
            edges.push_back(e);
            candidates=e.missing&free;
            world=e.world;
        }
        // Partition by the first new trace that hits this edge. Ordering
        // can change which optimum is returned but cannot change its cost.
        int w=worlds[world].leader;
        while(candidates) {
            U b=low(candidates);
            for(U a=candidates;a;a-=low(a)) {
                U t=low(a);
                if(U(strength(t,w))*bytes[id(b)]>U(strength(b,w))*bytes[id(t)]) b=t;
            }
            candidates^=b;
            free^=b;
            visit(chosen|b,free,spent+bytes[id(b)]);
        }
    }
};
}

// A successful result is a proposal. Validate all claims with check_archive.py
// before trusting it. On exhaustion return no partial optimality claim.
extern "C" int mw_obstructions(const int *x,const U *price,int n,int c,int h,int rank,
                              int budget,int limit,U *out) {
    if(n<0||n>64||c<2||c>64||(h!=1&&h!=3)||rank<1||rank>64||
       budget<0||budget>2||limit<1||limit>1000000)return -1;
    for(int i=0;i<n;++i) if(price[i]==0||price[i]>(U(1)<<44))return -1;
    try {
        Search solver(x,price,n,c,h,rank,budget,U(limit));
        solver.visit(0,solver.all,0);
        out[0]=solver.best; out[1]=solver.upper;
        out[2]=solver.nodes;out[3]=solver.tests;out[4]=solver.worlds.size();out[5]=solver.edges.size();
        int p=6;
        for(auto e:solver.edges) {
            out[p++]=solver.worlds[e.world].gone;
            out[p++]=e.missing;
        }
        return 1;
    } catch(const Exhausted &) {return 0;}
    catch(...) {return -1;}
}
