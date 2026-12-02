namespace juce { extern const char* const juce_compilationDate; extern const char* const juce_compilationTime; const char* const juce_compilationDate = __DATE__; const char* const juce_compilationTime = __TIME__; }
#include <juce_core/juce_core.h>
#include <juce_audio_basics/juce_audio_basics.h>
#include "MaqamEngine.h"
int main()
{
    auto evs = MaqamEngine::compose (0, 7, 4, {0,0,3,4,0,0,3,0}, 0, 8, 42);
    std::cout << "events: " << evs.size() << "\n";
    auto evs2 = MaqamEngine::compose (4, 2, 4, {0,0,3,4,0,0,3,0}, 1, 8, 42);
    bool qt=false; for (auto&e:evs2) if (std::fmod(e.pitch,1.0)!=0.0) qt=true;
    std::cout << "bayati quarter tones: " << (qt?"yes":"no") << "\n";
    auto mb = MaqamEngine::toMidiFile (evs2, 96.0);
    juce::MemoryInputStream is (mb, false);
    juce::MidiFile mf; mf.readFrom (is);
    std::cout << "midi tracks: " << mf.getNumTracks() << " ticks: " << mf.getTrack(0)->getEndTime() << "\n";
    std::vector<double> scale;
    for (float iv : maqamat()[1].ivs) scale.push_back (50+iv);
    auto det = MaqamEngine::detect (scale, 2);
    for (auto& d : det) std::cout << "detected: " << d.first << " score " << d.second << "\n";
    return 0;
}
