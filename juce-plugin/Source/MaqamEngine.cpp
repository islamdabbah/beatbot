#include "MaqamEngine.h"
#include <juce_audio_basics/juce_audio_basics.h>

static const int TPQ = 480;
static const char* RHYTHMS[4][8] = {
    {"D","x","T","x","D","x","T","x"}, // maqsum (8 steps)
    {"D","D","x","T","x","D","x","x"}, // saidi
    {"D","D","x","T","x","D","x","T"}, // baladi
    {"D","x","x","x","T","x","x","x"}, // wahda
};
static const int DOUM=36, TAK=38;

std::vector<Ev> MaqamEngine::compose (int maqamIdx, int rootPc, int octave,
                                      const std::vector<int>& progression,
                                      int rhythmIdx, int bars, int seed)
{
    std::mt19937 rng(seed);
    std::normal_distribution<double> jit(0.0, 9.0);
    const auto& mq = maqamat()[maqamIdx];
    double scale[14];
    int rootMidi = 12*(octave+1)+rootPc;
    for (int i=0;i<7;i++){ scale[i]=rootMidi+mq.ivs[i]; scale[i+7]=rootMidi+12+mq.ivs[i]; }
    std::vector<Ev> out;
    double bar = TPQ*4.0, step = bar/8.0;
    int lastDeg = 0;
    auto arc = [&](int b){ static const double a[8]={0.88,0.97,1.05,1.0,0.95,1.08,1.0,0.82}; return a[b%8]; };
    for (int b=0;b<bars;b++){
        double t0 = b*bar;
        int deg = progression[b % (int)progression.size()] % 7;
        // chords: triad 1-3-5
        double c0=scale[deg], c1=scale[deg+2], c2=scale[deg+4];
        int vel = (int)(82*arc(b));
        out.push_back({c0,vel-6,bar-30,t0,0});
        out.push_back({c1,vel-6,bar-30,t0+14,0});
        out.push_back({c2,vel-6,bar-30,t0+28,0});
        out.push_back({c0-12,vel-14,bar-30,t0+6,0});
        // bass pedal
        out.push_back({c0-24,92,bar-60,t0,2});
        if (b%2==1) out.push_back({c2-24,78,step,t0+bar-step,2});
        // rhythm
        for (int s=0;s<8;s++){
            if (RHYTHMS[rhythmIdx][s][0]=='D') out.push_back({(double)DOUM,112,step,t0+s*step,9});
            else if (RHYTHMS[rhythmIdx][s][0]=='T') out.push_back({(double)TAK,84,step,t0+s*step,9});
        }
        // lead: neighbor-motion walk + trill on long notes + breathing
        double pos=t0; int d=lastDeg;
        bool phraseEnd=(b%4==3);
        while (pos < t0+bar){
            double durs[3]={TPQ/2.0,TPQ*1.0,TPQ*2.0};
            double probs[3]={0.5,0.3,0.2};
            double pick=std::uniform_real_distribution<>(0,1)(rng), acc=0; int di=0;
            for(int i=0;i<3;i++){acc+=probs[i]; if(pick<=acc){di=i;break;}}
            double dur=durs[di];
            if (phraseEnd && pos>=t0+bar-TPQ) break;
            double p=scale[d%14];
            int lv=(int)(96*arc(b))+std::uniform_int_distribution<>(-6,6)(rng);
            if (dur>=TPQ*2 && std::uniform_real_distribution<>(0,1)(rng)<0.75){
                double up=scale[(d+1)%14];
                double t=pos; bool main=true;
                while (t<pos+dur-TPQ/2-TPQ/8){
                    out.push_back({main?p:up,std::uniform_int_distribution<>(78,100)(rng),TPQ/8.0-8,t,0});
                    t+=TPQ/8.0; main=!main;
                }
                out.push_back({p,lv-10,TPQ/2.0-20,pos+dur-TPQ/2.0,0});
            } else {
                out.push_back({p,lv,dur-24,pos,0});
            }
            static const int moves[5]={-2,-1,0,1,2};
            static const double mw[5]={0.1,0.4,0.1,0.4,0.2};
            double mp=std::uniform_real_distribution<>(0,1)(rng); double ma=0; int mv=0;
            for(int i=0;i<5;i++){ma+=mw[i]; if(mp<=ma){mv=moves[i];break;}}
            d=std::max(0,std::min(13,d+mv));
            pos+=dur;
        }
        lastDeg=d;
    }
    // humanize timing/velocity
    for (auto& e : out){
        if (e.chan==9) continue;
        e.at = std::max(0.0, e.at + jit(rng));
        e.vel = std::max(35, std::min(120, e.vel + (int)jit(rng)));
    }
    return out;
}

std::vector<std::pair<juce::String,int>> MaqamEngine::detect (const std::vector<double>& pitches, int topN)
{
    double hist[24]={0};
    for (double p: pitches){ int pc=((int)std::round(std::fmod(p,12.0)*2))%24; hist[pc]+=1.0; }
    double tot=0; for(double h:hist) tot+=h; if(tot<=0) return {};
    for(auto& h:hist) h/=tot;
    std::vector<std::pair<juce::String,int>> res;
    for (auto& mq : maqamat()){
        double best=-9; int bestRoot=0;
        for (int root=0;root<12;root++){
            double inS=0,outS=0;
            bool tmpl[24]={false};
            for (float iv: mq.ivs) tmpl[((int)std::round(iv*2)+root*2)%24]=true;
            for (int i=0;i<24;i++) (tmpl[i]?inS:outS)+=hist[i];
            double score=inS-1.6*outS+0.5*hist[(root*2)%24];
            if (score>best){best=score;bestRoot=root;}
        }
        static const char* NN[12]={"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
        res.push_back({juce::String(mq.id)+" on "+juce::String(NN[bestRoot]), (int)std::round(best*1000)});
    }
    std::sort(res.begin(),res.end(),[](auto&a,auto&b){return a.second>b.second;});
    if ((int)res.size()>topN) res.resize(topN);
    return res;
}

juce::MemoryBlock MaqamEngine::toMidiFile (const std::vector<Ev>& evs, double bpm)
{
    juce::MidiFile mf;
    mf.setTicksPerQuarterNote(TPQ);
    juce::MidiMessageSequence seq;
    double tpq_ms = 60000.0/bpm/TPQ;
    for (auto& e : evs){
        double startS = e.at*tpq_ms/1000.0, durS = e.dur*tpq_ms/1000.0;
        int base=(int)e.pitch; bool quarter=std::fmod(e.pitch,1.0)!=0.0;
        if (quarter && e.chan!=9){
            seq.addEvent(juce::MidiMessage::pitchWheel(e.chan,8192+2048),startS);
            seq.addEvent(juce::MidiMessage::pitchWheel(e.chan,8192),startS+durS);
        }
        seq.addEvent(juce::MidiMessage::noteOn(e.chan,base,(juce::uint8)e.vel),startS);
        seq.addEvent(juce::MidiMessage::noteOff(e.chan,base),startS+durS);
    }
    seq.updateMatchedPairs();
    mf.addTrack(seq);
    juce::MemoryOutputStream os;
    mf.writeTo(os);
    return os.getMemoryBlock();
}
