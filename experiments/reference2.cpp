// V2 three-channel fresh reference. No includes from the auditor or batch kernel.
// Each span supplies (host, start_ns, end_ns, status) and each log supplies
// (host, severity). Row offsets delimit one raw trace. Only JSON decoding,
// ID validation and a fixed service-name dictionary are shared across masks.
#include <algorithm>
#include <cstdint>
#include <vector>
using std::vector;
using I = int64_t;

extern "C" int64_t independent_replay(int n, int C, int rank, const I *cuts,
   const int *weights, const int *span_offsets, const I *spans,
   const int *log_offsets, const int *logs, int *output) {
    vector<int> severity(C),failed(C+1),level(C);
    vector<I> duration(C);
    vector<int> ballots(3*C*n);
    I visits=0;
    auto infer=[&](int erase1,int erase2) {
        int kept=0;
        for(int t=0;t<n;++t) {
            if(t==erase1 || t==erase2) continue;
            ++visits;
            std::fill(duration.begin(),duration.end(),-1);
            std::fill(failed.begin(),failed.end(),0);
            std::fill(severity.begin(),severity.end(),0);
            for(int j=span_offsets[t];j<span_offsets[t+1];j++) {
                auto p=spans+4*j;
                int s=p[0];
                if(s<0 || s>C) continue;
                if(p[3]==2) failed[s]=1;
                if(s<C) duration[s]=std::max(duration[s],p[2]-p[1]);
            }
            for(int j=log_offsets[t];j<log_offsets[t+1];j++){
                int s=logs[2*j];
                if(s>=0 && s<C) severity[s]=std::max(severity[s],logs[2*j+1]);
            }
            for(int s=0;s<C;++s) {
                int bin=0;
                while(bin<23 && duration[s]>=cuts[23*s+bin]) ++bin;
                level[s]=bin;
            }
            for(int s=0;s<C;++s) {
                int value=0;
                if(duration[s]>=0) {
                    int peer=0,alarm=0;
                    for(int k=0;k<C;++k) if(k!=s && duration[k]>=0) {
                        peer=std::max(peer,level[k]);
                        if(failed[k] || severity[k]>=13) alarm=1;
                    }
                    int log_class=severity[s]>=17?2:severity[s]>=13?1:0;
                    int address=1+level[s]*192+(peer/3)*24+failed[s]*12+log_class*4+alarm*2+failed[C];
                    value=weights[address];
                }
                int channel=(failed[s] || severity[s]>=17)?2:severity[s]>=13?1:0;
                for(int a=0;a<3;++a)
                    ballots[(3*s+a)*n+kept]=a==channel?value:0;
            }
            ++kept;
        }
        for(int c=0;c<C;c++) {
            int score=0;
            for(int a=0;a<3;++a) {
                auto start=ballots.begin()+(3*c+a)*n;
                std::sort(start,start+kept);
                int total=0;
                for(int j=0;j<rank && j<kept;++j) total+=start[kept-j-1];
                score=std::max(score,total);
            }
            *output++=score;
        }
    };
    infer(-1,-1);
    for(int i=0;i<n;i++) infer(i,-1);
    for(int i=0;i<n;i++) for(int j=i+1;j<n;j++) infer(i,j);
    return visits;
}
