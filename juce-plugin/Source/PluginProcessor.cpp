#include "PluginProcessor.h"
#include "PluginEditor.h"

MixElDabbahProcessor::MixElDabbahProcessor()
    : AudioProcessor (BusesProperties().withInput ("In", juce::AudioChannelSet::stereo(), true)
                                       .withOutput ("Out", juce::AudioChannelSet::stereo(), true))
{}

void MixElDabbahProcessor::prepareToPlay (double sr, int)
{
    capSr = sr > 0 ? sr : 44100.0;
    if (! capturing.load())
        capBuf.assign ((size_t) (capSr * 600.0), 0.0f);   // 10 min mono, allocated here, never on the audio thread
}

void MixElDabbahProcessor::startCapture() { capLen = 0; capturing = true; }

bool MixElDabbahProcessor::stopCaptureToFile (const juce::File& wav)
{
    capturing = false;
    const int n = capLen.load();
    if (n < (int) capSr) return false;                      // under one second: nothing useful
    juce::AudioBuffer<float> b (1, n);
    b.copyFrom (0, 0, capBuf.data(), n);
    wav.deleteFile();
    std::unique_ptr<juce::FileOutputStream> os (wav.createOutputStream());
    if (os == nullptr) return false;
    juce::WavAudioFormat fmt;
    std::unique_ptr<juce::AudioFormatWriter> w (fmt.createWriterFor (os.get(), capSr, 1, 24, {}, 0));
    if (w == nullptr) return false;
    os.release();                                           // writer owns the stream now
    return w->writeFromAudioSampleBuffer (b, 0, n);
}

void MixElDabbahProcessor::processBlock (juce::AudioBuffer<float>& buffer, juce::MidiBuffer& midi)
{
    // IMPORTANT: this plugin sits on a track or the master, so audio must pass through UNTOUCHED.
    if (capturing.load() && ! capBuf.empty())
    {
        const int ns = buffer.getNumSamples(), nc = juce::jmax (1, buffer.getNumChannels());
        int pos = capLen.load();
        for (int i = 0; i < ns && pos < (int) capBuf.size(); ++i, ++pos)
        {
            float m = 0.0f;
            for (int ch = 0; ch < buffer.getNumChannels(); ++ch) m += buffer.getReadPointer (ch)[i];
            capBuf[(size_t) pos] = m / (float) nc;
        }
        capLen = pos;
    }
    // live maqam analysis of incoming MIDI
    std::vector<double> pitches;
    for (auto meta : midi)
        if (meta.getMessage().isNoteOn())
            pitches.push_back (meta.getMessage().getNoteNumber());
    if (pitches.size() >= 3){
        auto res = MaqamEngine::detect (pitches, 1);
        if (!res.empty()) lastAnalysis = res[0].first;
    }
    // pass MIDI through; generated MIDI is exported via drag-out/file
    // audible reply signal (only when الصوت = صوت + كتابة): a short quiet 880 Hz blip, decaying fast
    if (chimeLeft.load() > 0)
    {
        const int total = juce::jmax (1, (int) (0.18 * capSr));
        const int n = juce::jmin (buffer.getNumSamples(), chimeLeft.load());
        for (int i = 0; i < n; ++i)
        {
            const int pos = total - chimeLeft.load() + i;
            const float t = (float) pos / (float) capSr;
            const float env = std::exp (-t * 18.0f);
            const float s = 0.12f * env * std::sin (2.0 * juce::MathConstants<double>::pi * 880.0 * t);
            for (int ch = 0; ch < buffer.getNumChannels(); ++ch)
                buffer.addSample (ch, i, s);
        }
        chimeLeft = chimeLeft.load() - n;
    }
}

void MixElDabbahProcessor::getStateInformation (juce::MemoryBlock& dest)
{
    juce::XmlElement xml ("BeatBotSettings");
    xml.setAttribute ("arabic", uiArabic);
    xml.setAttribute ("dark", uiDark);
    xml.setAttribute ("soundVoice", soundVoice);
    xml.setAttribute ("ytLearn", ytLearn);
    xml.setAttribute ("uiSize", uiSize);
    juce::AudioProcessor::copyXmlToMemoryBlock (xml, dest);
}

void MixElDabbahProcessor::setStateInformation (const void* data, int size)
{
    if (auto xml = juce::AudioProcessor::getXmlFromBinary (data, size))
    {
        uiArabic = xml->getBoolAttribute ("arabic", true);
        uiDark = xml->getBoolAttribute ("dark", true);
        soundVoice = xml->getBoolAttribute ("soundVoice", true);
        ytLearn = xml->getBoolAttribute ("ytLearn", false);
        uiSize = xml->getIntAttribute ("uiSize", 1);
    }
}

void MixElDabbahProcessor::generate (int maqamIdx, int rootPc, int rhythmIdx, int bars)
{
    auto evs = MaqamEngine::compose (maqamIdx, rootPc, 4, {0,0,3,4,0,0,3,0}, rhythmIdx, bars, 42);
    lastMidi = MaqamEngine::toMidiFile (evs, 96.0);
}

juce::AudioProcessorEditor* MixElDabbahProcessor::createEditor() { return new MixElDabbahEditor (*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new MixElDabbahProcessor(); }
