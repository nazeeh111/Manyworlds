// Fixed deployment only: six owners, three disjoint channels, top five, <=48 rows.
// Each population is <=2^48. Products only combine disjoint variable families.
// Coefficients count survivors internally. The ABI returns deletion order.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>
using U = std::uint64_t;
namespace {
constexpr int N=48, C=6, H=18, R=5, V=63, M=R*V;
using Poly=std::array<U,N+1>;
struct Pascal{
    Poly a[N+1]{};
    constexpr Pascal(){
        a[0][0]=1;
        for(int i=1;i<=N;i++){
            a[i][0]=1;
            for(int j=1;j<=i;j++) a[i][j]=a[i-1][j]+a[i-1][j-1];
        }
    }
};
constexpr Pascal choose{};
struct Entry{
    int points,channel,degree;
    Poly ways;
};
struct Partial{
    int keys[M+1],n=0;
    U cnt[M+1]{};
    void put(int s,U v){
        if(!cnt[s])keys[n++]=s;
        cnt[s]+=v;
    }
};

void distribution(int* votes,int n,int h,std::vector<Entry>& entries){
    std::sort(votes,votes+n,std::greater<int>());
    Partial small[R];
    small[0].put(0,1);
    int index[M+1]{};
    auto add=[&](int score,int k,U amount){
        if(!index[score]){
            entries.push_back(Entry{score,h,0,{}});
            index[score]=int(entries.size());
        }
        auto& term=entries[index[score]-1];
        term.degree=std::max(term.degree,k);
        term.ways[k]+=amount;
    };
    for(int i=0;i<n;i++){
        // Complete at position i. Any subset of the remaining n-i-1 is legal.
        auto& prev=small[R-1];
        for(int j=0;j<prev.n;j++){
            int s=prev.keys[j];
            for(int k=0;k<n-i;k++)add(s+votes[i],R+k,prev.cnt[s]*choose.a[n-i-1][k]);
        }
        for(int k=std::min(i,R-2);k>=0;k--){
            auto& p=small[k];
            for(int j=0;j<p.n;j++){
                int s=p.keys[j];
                small[k+1].put(s+votes[i],p.cnt[s]);
            }
        }
    }
    for(int k=1;k<R;k++){
        auto& p=small[k];
        for(int j=0;j<p.n;j++)add(p.keys[j],k,p.cnt[p.keys[j]]);
    }
}

void convolve(Poly& a,int r,const Poly& b,int t){
    // b[0] = 1 for every prefix distribution. Traverse down so higher
    // coefficients receive additions only after their own multiplication.
    for(int i=r;i>=0;i--){
        U factor=a[i];
        if(!factor)continue;
        for(int j=1;j<=t;j++)a[i+j]+=factor*b[j];
    }
}

__attribute__((noinline)) void compute(const int* records, int n,U* out){
    int blocks[H][N],size[H]{},zero=0;
    for(int j=0;j<n;j++){
        int q=records[j];
        if(q==0)zero++;
        else blocks[q>>6][size[q>>6]++]=q&63;
    }
    std::vector<Entry> entries;
    entries.reserve(2*n+1);
    int live[H],g=0;
    for(int h=0;h<H;h++)if(size[h]){
        distribution(blocks[h],size[h],h,entries);
        live[g++]=h;
    }
    // The leading channel also identifies the leading service. Process
    // lower priority channels first so the next candidate owns all ties.
    std::sort(entries.begin(),entries.end(),[](const Entry& a,const Entry& b){
        return a.points!=b.points?a.points<b.points:a.channel>b.channel;
    });
    Poly prefix[H]{},winner[C+1]{};
    int degree[H]{};
    for(auto& x:prefix)x[0]=1;
    winner[C][0]=1; // No active ballots survived.
    for(auto& e:entries){
        Poly a=e.ways;
        int r=e.degree;
        for(int j=0;j<g;j++){
            int h=live[j];
            if(h==e.channel || !degree[h])continue;
            convolve(a,r,prefix[h],degree[h]);
            r+=degree[h];
        }
        for(int j=0;j<=r;j++)winner[e.channel/3][j]+=a[j];
        for(int j=0;j<=e.degree;j++)prefix[e.channel][j]+=e.ways[j];
        degree[e.channel]=std::max(degree[e.channel],e.degree);
    }
    for(int c=0;c<=C;c++){
        convolve(winner[c],n-zero,choose.a[zero],zero);
        for(int k=0;k<=n;k++)*out++=winner[c][n-k];
    }
}
}

extern "C" int mw_census(const int* records,int n,U* out,int repetitions) {
    if(n<0 || n>N || repetitions<1 || repetitions>32768)return 0;
    for(int i=0;i<n;i++){
        int q=records[i];
        if(q<0 || q>=H*64 || (q && !(q&63)))return 0;
    }
    for(int r=0;r<repetitions;r++)compute(records,n,out);
    return repetitions;
}
