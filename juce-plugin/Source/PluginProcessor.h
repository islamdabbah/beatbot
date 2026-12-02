#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_audio_formats/juce_audio_formats.h>
#include "MaqamEngine.h"
#include "Sidecar.h"

class MixElDabbahProcessor : public juce::AudioProcessor
{
public:
    MixElDabbahProcessor();
    void prepareToPlay (double sr, int) override;
    void releaseResources() override {}
    void processBlock (juce::AudioBuffer<float>&, juce::MidiBuffer&) override;
    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }
    const juce::String getName() const override { return "BeatBot"; }
    bool acceptsMidi() const override { return true; }
    bool producesMidi() const override { return true; }
    double getTailLengthSeconds() const override { return 0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram (int) override {}
    const juce::String getProgramName (int) override { return {}; }
    void changeProgramName (int, const juce::String&) override {}
    void getStateInformation (juce::MemoryBlock&) override;   // persists the UI settings in the DAW session
    void setStateInformation (const void*, int) override;

    // UI settings, persisted by getStateInformation/setStateInformation (editor mirrors these)
    bool uiArabic = true, uiDark = true, soundVoice = true, ytLearn = false;
    int uiSize = 1;                     // 0 صغير 1 عادي 2 كبير (editor scales the UI from this)
    void playChime() { chimeLeft = (int) (0.18 * capSr); }   // audible reply signal when الصوت = صوت + كتابة

    // called from editor
    void generate (int maqamIdx, int rootPc, int rhythmIdx, int bars);
    // "listen on the track": copies the incoming audio (mono mix, up to 10 min) while capturing
    void startCapture();
    bool stopCaptureToFile (const juce::File& wav);   // false if nothing captured
    bool isCapturing() const { return capturing.load(); }
    juce::MemoryBlock lastMidi;
    juce::String lastAnalysis;
    // Local Python engine (listener, consult, host pipeline). Command is configurable;
    // default assumes Python launcher on Windows. NOT yet run on Windows.
    std::unique_ptr<Sidecar> sidecar { std::make_unique<Sidecar> (Sidecar::defaultCommand()) };

private:
    std::vector<float> capBuf;
    std::atomic<int> capLen { 0 };
    std::atomic<bool> capturing { false };
    std::atomic<int> chimeLeft { 0 };
    double capSr = 44100.0;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (MixElDabbahProcessor)
};
