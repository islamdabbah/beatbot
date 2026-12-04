#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "PluginProcessor.h"

// pill-shaped segmented control (e.g. عربي | EN), like the approved settings mockup
class SegmentedPill : public juce::Component
{
public:
    std::function<void(int)> onChange;
    void setOptions (const juce::StringArray& o) { options = o; repaint(); }
    juce::StringArray getOptions() const { return options; }
    void setSelected (int i) { sel = juce::jlimit (0, juce::jmax (0, options.size() - 1), i); repaint(); }
    int getSelected() const { return sel; }
    void paint (juce::Graphics& g) override
    {
        auto r = getLocalBounds().toFloat();
        g.setColour (juce::Colour (0xff26282c));
        g.fillRoundedRectangle (r, r.getHeight() / 2.0f);
        if (options.size() > 0 && sel >= 0 && sel < options.size())
        {
            const float w = r.getWidth() / (float) options.size();
            auto hi = r.withTrimmedLeft (w * (float) sel).withWidth (w).reduced (3.0f);
            g.setColour (juce::Colours::white);
            g.fillRoundedRectangle (hi, hi.getHeight() / 2.0f);
        }
        g.setFont (14.0f);
        for (int i = 0; i < options.size(); ++i)
        {
            g.setColour (i == sel ? juce::Colours::black : juce::Colours::lightgrey);
            auto seg = getLocalBounds().toFloat().withTrimmedLeft (getWidth() / (float) options.size() * i)
                                                 .withWidth (getWidth() / (float) options.size());
            g.drawFittedText (options[i], seg.toNearestInt(), juce::Justification::centred, 1);
        }
    }
    void mouseUp (const juce::MouseEvent& e) override
    {
        if (options.isEmpty() || onChange == nullptr) return;
        const int i = juce::jlimit (0, options.size() - 1, e.x * options.size() / juce::jmax (1, getWidth()));
        if (i != sel) { sel = i; repaint(); onChange (i); }
    }
private:
    juce::StringArray options;
    int sel = 0;
};

// iOS-style toggle switch, like the approved settings mockup
class ToggleSwitch : public juce::Component
{
public:
    std::function<void(bool)> onChange;
    void setOn (bool v) { on = v; repaint(); }
    bool isOn() const { return on; }
    void paint (juce::Graphics& g) override
    {
        auto r = getLocalBounds().toFloat().reduced (2.0f);
        g.setColour (on ? juce::Colours::white : juce::Colour (0xff3a3d42));
        g.fillRoundedRectangle (r, r.getHeight() / 2.0f);
        g.setColour (on ? juce::Colours::black : juce::Colours::lightgrey);
        const float d = r.getHeight();
        auto knob = on ? r.removeFromRight (d) : r.removeFromLeft (d);
        g.fillEllipse (knob.reduced (3.0f));
    }
    void mouseUp (const juce::MouseEvent&) override { on = ! on; repaint(); if (onChange) onChange (on); }
private:
    bool on = false;
};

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
    juce::TextButton generateBtn;
    juce::Label dragLabel, analysisLabel;
    // chat panel (typing, paste works in JUCE TextEditor) + audio analysis
    juce::TextEditor chatLog, chatIn;
    juce::TextButton sendBtn, analyzeBtn;
    std::unique_ptr<juce::FileChooser> chooser;
    juce::var currentProposal;
    // modes: 0 arrange only, 1 mix+master only, 2 sound engineering, 3 full chain
    juce::TextButton modeBtn[4];
    juce::ComboBox contentBox;
    juce::TextButton pickAudioBtn, runBtn;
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
    juce::TextButton refBtn, yesBtn, noBtn, openYtBtn;
    juce::Label refLabel;
    juce::TextButton listenBtn;
    juce::var refState, refPlay, confirmedRef;
    // settings + about (overlay inside the editor) — layout matches his approved 5-box mockup:
    // card 1: اللغة / الشكل الغامق, card 2: الصوت / تعلّم من يوتيوب, card 3: حجم نافذة البرنامج, About at the bottom
    struct GearButton : public juce::Button
    {
        GearButton() : juce::Button ("settings") {}
        void paintButton (juce::Graphics& g, bool highlighted, bool down) override
        {
            auto r = getLocalBounds().toFloat().reduced (5.0f);
            const float cx = r.getCentreX(), cy = r.getCentreY();
            const float ro = r.getWidth() * 0.42f, ri = ro * 0.55f;
            juce::Path p;
            for (int i = 0; i < 8; ++i)
            {
                const float a = juce::MathConstants<float>::twoPi * i / 8.0f;
                p.addRoundedRectangle (cx + ro * std::sin (a) - ro * 0.16f, cy - ro * std::cos (a) - ro * 0.16f,
                                       ro * 0.32f, ro * 0.32f, ro * 0.1f);
            }
            p.addEllipse (cx - ro, cy - ro, ro * 2.0f, ro * 2.0f);
            p.addEllipse (cx - ri, cy - ri, ri * 2.0f, ri * 2.0f);
            p.setUsingNonZeroWinding (false);
            g.setColour ((down || highlighted) ? juce::Colours::white : juce::Colour (0xffd4af37));
            g.fillPath (p);
        }
    };
    GearButton settingsBtn;
    SegmentedPill langPill, soundPill, sizePill;
    ToggleSwitch darkSwitch, ytSwitch;
    juce::Label settingsTitle, langTitle, langSub, darkTitle, darkSub, soundTitle, soundSub,
                ytTitle, ytSub, sizeTitle, sizeSub;
    juce::Rectangle<int> cardBounds[3];
    juce::Label aboutTitle, creditLabel, phoneLabel;
    // home/welcome screen (his approved mockup: robot + BEATBOT + credit), tap anywhere to enter the chat
    struct ClickLayer : public juce::Component
    {
        std::function<void()> onClick;
        void mouseDown (const juce::MouseEvent&) override { if (onClick) onClick(); }
    };
    ClickLayer homeLayer;
    juce::Image robotImage;
    juce::ImageComponent robotComp;
    juce::Label homeTitle, homeDesc, homeCredit, homePhone, homeVersion;
    bool homeOpen = true;
    void showHome (bool);
    void updateVisibility();
    juce::Image portraitImage;
    juce::ImageComponent portraitComp;   // his approved portrait, settings/About page
    juce::Rectangle<int> aboutBoxBounds; // the framed About box pinned to the settings page bottom
    bool darkMode = true, arabicUi = true, settingsOpen = false;
    // confirmed screen graph (his voice 8:33-8:35, repair-first 8:58-8:59): home -> choice ->
    // [A chat | B needs -> reference source (YouTube picker exactly as his mockup | OS file | none)
    // -> input source (DAW | "عندي أغنية على الجهاز") -> analysis+repair progress ->
    // detected maqam confirm -> plan runs -> tracks list -> chat]. Screens 1-8 are paint-drawn
    // with hit zones.
    int screen = 0;   // 0 home, 1 choice, 2 needs, 3 ref source, 4 yt picker, 5 input source,
                      // 6 progress (analysis + repair steps), 7 detected, 8 tracks, 9 chat
    bool needSel[4] = { false, false, false, false };   // ميكس، ماستر، توزيع، هندسة صوت
    int ytSelected = -1;
    juce::var refResults;                               // YouTube search results for the 3x2 grid
    juce::StringArray planLines, trackLines;
    juce::String detectedMaqam, detectedRoot;
    double detectedBpm = 0.0, detectedDurationSec = 0.0;
    juce::var detectedSections;
    bool maqamUncertain = false;
    juce::String maqamWarning;
    uint32_t activeRunToken = 0;
    juce::String progressTitle, progressSub, tracksStatus;   // screen 6 header + screen 8 error line
    juce::File pickedReference, pickedInput;
    juce::Array<juce::Rectangle<int>> hitRects;
    juce::Array<std::function<void()>> hitActions;
    void showScreen (int);
    void paintScreens (juce::Graphics&);
    void mouseUp (const juce::MouseEvent&) override;
    void computePlan();
    void pickReferenceFile();
    void pickInputFile();
    void startRun();
    void runArrangement();   // screen 7 confirm -> flow_deliver -> fill tracks -> screen 8
    void ytPickerSearch();   // screen 4: yt_search cmd fills the 3x2 grid (embed preview only)
    void applyTheme();
    void showSettings (bool);
    void updateRefEnabled();   // تعلّم من يوتيوب toggle gates the YouTube reference controls
    static juce::String creditText();
    static juce::String settingsCreditText();
    static juce::String greetingText();
    static juce::String phoneText();
    // every UI string follows the selected language (his acceptance bar, Dec 3 FL run):
    // arabicUi -> Arabic everywhere, English -> English everywhere. CharPointer_UTF8 keeps the
    // Arabic bytes correct regardless of compiler codepage flags.
public:
    // ---- automated UI smoke harness hooks (drive the real editor, not a mock) ----
    static bool smokeMode;                 // file choosers cannot open headless: skip them
    void uiTestShowScreen (int s) { showScreen (s); hitRects.clear(); hitActions.clear(); }   // zones are per screen
    int  uiTestChildButtonCount() const
    {
        int n = 0;
        for (auto* c : getChildren())
            if (auto* b = dynamic_cast<juce::Button*> (c))
                if (b->isVisible() && b->isEnabled()) ++n;
        return n;
    }
    int  uiTestAllChildButtonsCount() const;
    juce::String uiTestClickChildButton (int idx);
    void uiTestSetChatText (const juce::String& t) { chatIn.setText (t, juce::dontSendNotification); }
    void uiTestSetRefText (const juce::String& t)  { refIn.setText (t, juce::dontSendNotification); }
    juce::String uiTestChatLog() const { return chatLog.getText(); }
    juce::String uiTestDetectedMaqam() const { return detectedMaqam; }
    juce::String uiTestDetectedRoot() const  { return detectedRoot; }
    double uiTestDetectedBpm() const         { return detectedBpm; }
    bool uiTestIsMaqamUncertain() const      { return maqamUncertain; }
    int  uiTestTrackCount() const            { return trackLines.size(); }
    juce::String uiTestTracksStatus() const  { return tracksStatus; }
    juce::String uiTestMaqamWarning() const  { return maqamWarning; }
    juce::String uiTestLastSidecarDebug() const { return proc.sidecar ? proc.sidecar->getLastDebug() : juce::String{}; }
    void uiTestSettings (bool on) { showSettings (on); }
    void uiTestLanguage (bool ar) { arabicUi = ar; proc.uiArabic = ar; applyTheme(); resized(); repaint(); }
    void uiTestSetMode (int m) { setMode (m); }
    void uiTestSetAudio (const juce::File& f) { selectedAudio = f; }
    void uiTestStartRun() { startRun(); }
    void uiTestRunArrangement() { runArrangement(); }
    int  uiTestScreen() const { return screen; }
    int  uiTestHitCount() const { return hitRects.size(); }
    juce::Rectangle<int> uiTestHit (int i) const { return hitRects[i]; }
    void uiTestInvoke (int i) { if (i >= 0 && i < hitActions.size() && hitActions[i] != nullptr) hitActions[i](); }
    juce::String uiTestState() const;
    int uiTestSkippedDialogs() const { return smokeDialogsSkipped; }
    int smokeDialogsSkipped = 0;
private:
    juce::String tr (const char* ar, const char* en) const
    { return arabicUi ? juce::String (juce::CharPointer_UTF8 (ar)) : juce::String (en); }
    juce::String modeHintText (int m) const;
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
