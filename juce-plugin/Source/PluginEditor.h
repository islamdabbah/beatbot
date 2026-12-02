#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "PluginProcessor.h"

class MixElDabbahEditor : public juce::AudioProcessorEditor, private juce::Timer
{
public:
    explicit MixElDabbahEditor (MixElDabbahProcessor&);
    void paint (juce::Graphics&) override;
    void resized() override;
private:
    void timerCallback() override;
    MixElDabbahProcessor& proc;
    juce::ComboBox maqamBox, rootBox, rhythmBox;
    juce::TextButton generateBtn { "توليد / Generate" };
    juce::Label dragLabel, analysisLabel;
    // chat panel (typing, paste works in JUCE TextEditor) + audio analysis
    juce::TextEditor chatLog, chatIn;
    juce::TextButton sendBtn { "ابعت / Send" }, analyzeBtn { "حلّل ملف صوت / Analyze audio" };
    std::unique_ptr<juce::FileChooser> chooser;
    juce::var currentProposal;
    // modes: 0 arrange only, 1 mix+master only, 2 sound engineering, 3 full chain
    juce::TextButton modeBtn[4];
    juce::ComboBox contentBox;
    juce::TextButton pickAudioBtn { "اختار ملف الصوت / Pick audio" }, runBtn { "شغّل / Run" };
    juce::Label modeHint;
    int mode = 3;
    juce::File selectedAudio;
    juce::var flowState;
    void setMode (int);
    void runMode();
    void showRunResult (const juce::var&);
    void showFlowReply (const juce::var&);
    juce::File outputRoot() const;
    // reference confirm loop: name -> play in the YouTube panel -> yes/no (no = his own reference)
    juce::TextEditor refIn;
    juce::TextButton refBtn { "ابحث عن مرجع / Find reference" }, yesBtn { "أيوه" }, noBtn { "لا" }, openYtBtn { "افتح في يوتيوب" };
    juce::Label refLabel;
    juce::TextButton listenBtn { "استمع على التراك / Listen on track" };
    juce::var refState, refPlay, confirmedRef;
    // settings + about (overlay inside the editor)
    juce::TextButton settingsBtn { "\xE2\x9A\x99" }, langBtn, darkBtn, closeSettingsBtn;
    juce::Label aboutTitle, creditLabel, phoneLabel;
    juce::Image portraitImage;
    juce::ImageComponent portraitComp;   // his approved portrait, settings/About page
    juce::Rectangle<int> aboutBoxBounds; // the framed About box pinned to the settings page bottom
    bool darkMode = true, arabicUi = true, settingsOpen = false;
    void applyTheme();
    void showSettings (bool);
    static juce::String creditText();
    static juce::String settingsCreditText();
    static juce::String greetingText();
    static juce::String phoneText();
   #if JUCE_WEB_BROWSER
    std::unique_ptr<juce::WebBrowserComponent> ytPanel;
    void ensureYtPanel();   // only when built with a web view (Windows WebView2: NOT verified)
   #endif
    void refSend (const juce::String& text, bool asQuery);
    void showRefReply (const juce::var&);
    void addChat (const juce::String& who, const juce::String& text);
    void sendChat();
    void analyzeFile (const juce::File&);
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (MixElDabbahEditor)
};
