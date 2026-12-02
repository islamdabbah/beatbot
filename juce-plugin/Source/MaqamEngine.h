#pragma once
#include <vector>
#include <string>
#include <random>
#include <juce_core/juce_core.h>

// Maqam intervals in semitones (0.5 = quarter tone)
struct MaqamDef { const char* id; const char* nameAr; float ivs[7]; };
inline const std::vector<MaqamDef>& maqamat()
{
    static const std::vector<MaqamDef> m = {
        {"kurd","كورد",{0,1,3,5,7,8,10}},
        {"hijaz","حجاز",{0,1,4,5,7,8,11}},
        {"nahawand","نهاوند",{0,2,3,5,7,8,11}},
        {"rast","راست",{0,2,3.5f,5,7,9,10.5f}},
        {"bayati","بياتي",{0,1.5f,3,5,7,8,10}},
        {"saba","صبا",{0,1.5f,3,4,7,8,10}},
        {"ajam","عجم",{0,2,4,5,7,9,11}},
        {"sikah","سيكا",{0,1.5f,3.5f,5,7,8.5f,10.5f}},
    };
    return m;
}

struct Ev { double pitch; int vel; double dur; double at; int chan; };

class MaqamEngine
{
public:
    // generate humanized parts: lead/chords/bass/rhythm events
    static std::vector<Ev> compose (int maqamIdx, int rootPc, int octave,
                                    const std::vector<int>& progression,
                                    int rhythmIdx, int bars, int seed);
    // detect maqam candidates from pitches
    static std::vector<std::pair<juce::String,int>> detect (const std::vector<double>& pitches, int topN=3);
    // write events to a Standard MIDI File in memory
    static juce::MemoryBlock toMidiFile (const std::vector<Ev>& evs, double bpm);
};
