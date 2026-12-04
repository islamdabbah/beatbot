#include "PluginEditor.h"
#include <BinaryData.h>

bool MixElDabbahEditor::smokeMode = false;

// juce::String(const char*) widens UTF-8 bytes as ASCII/Latin-1, so any Arabic narrow
// literal passed that way renders as mojibake. Every such literal goes through this.
static juce::String U (const char* utf8) { return juce::String (juce::CharPointer_UTF8 (utf8)); }
// StringArray's initializer_list takes const char* (same Latin-1 widening), so build it through U()
static juce::StringArray utf8List (std::initializer_list<const char*> items)
{
    juce::StringArray a;
    for (auto* s : items) a.add (U (s));
    return a;
}

MixElDabbahEditor::MixElDabbahEditor (MixElDabbahProcessor& p) : AudioProcessorEditor (p), proc (p)
{
    setSize (960, 920);
    chatLog.setMultiLine (true); chatLog.setReadOnly (true); chatLog.setScrollbarsShown (true);
    chatLog.setColour (juce::TextEditor::backgroundColourId, juce::Colour (0xff1c1f25));
    chatIn.setMultiLine (false); chatIn.setTextToShowWhenEmpty (tr ("اكتب أو الصق هنا...", "Type or paste here..."), juce::Colours::grey);
    chatIn.onReturnKey = [this]{ sendChat(); };
    sendBtn.onClick = [this]{ sendChat(); };
    analyzeBtn.onClick = [this]{
        if (smokeMode) { ++smokeDialogsSkipped; return; }
        chooser = std::make_unique<juce::FileChooser> (tr ("اختار ملف صوت", "Choose an audio file"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
        chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                              [this] (const juce::FileChooser& fc) { if (fc.getResult().existsAsFile()) analyzeFile (fc.getResult()); });
    };
    addAndMakeVisible (chatLog); addAndMakeVisible (chatIn);
    addAndMakeVisible (sendBtn); addAndMakeVisible (analyzeBtn);
    static const char* roots[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
    int i=0;
    for (auto& m : maqamat()) maqamBox.addItem (juce::String (juce::CharPointer_UTF8 (m.nameAr)) + " - " + m.id, ++i);
    for (int r=0;r<12;r++) rootBox.addItem (roots[r], r+1);
    static const char* rhythmsAr[4] = {"مقسوم","صعيدي","بلدي","واحدة"};
    static const char* rhythmsEn[4] = {"Maqsum","Saidi","Baladi","Wahda"};
    for (int r=0;r<4;r++) rhythmBox.addItem (tr (rhythmsAr[r], rhythmsEn[r]), r+1);
    maqamBox.setSelectedId (1); rootBox.setSelectedId (8); rhythmBox.setSelectedId (1);
    addAndMakeVisible (maqamBox); addAndMakeVisible (rootBox); addAndMakeVisible (rhythmBox);
    addAndMakeVisible (generateBtn);
    generateBtn.onClick = [this]{
        proc.generate (maqamBox.getSelectedId()-1, rootBox.getSelectedId()-1, rhythmBox.getSelectedId()-1, 8);
        auto f = juce::File::getSpecialLocation (juce::File::userDesktopDirectory)
                     .getChildFile ("mixeldabbah.mid");
        f.replaceWithData (proc.lastMidi.getData(), proc.lastMidi.getSize());
        dragLabel.setText ("MIDI ready: " + f.getFullPathName(), juce::dontSendNotification);
    };
    dragLabel.setText (tr ("اسحب الميدي من هنا", "drag MIDI out"), juce::dontSendNotification);
    dragLabel.setJustificationType (juce::Justification::centred);
    addAndMakeVisible (dragLabel);
    analysisLabel.setJustificationType (juce::Justification::centredRight);
    addAndMakeVisible (analysisLabel);
    // ---- mode selector (dark + amber), content type, run ----
    static const char* modeNamesAr[4] = { "توزيع فقط", "ميكس وماستر", "هندسة صوت", "السلسلة كلها" };
    static const char* modeNamesEn[4] = { "Arrange", "Mix+Master", "Sound Eng", "Full chain" };
    for (int m = 0; m < 4; ++m)
    {
        modeBtn[m].setButtonText (tr (modeNamesAr[m], modeNamesEn[m]));
        modeBtn[m].setClickingTogglesState (true);
        modeBtn[m].setRadioGroupId (101);
        modeBtn[m].setColour (juce::TextButton::buttonColourId, juce::Colour (0xff1c1f25));
        modeBtn[m].setColour (juce::TextButton::buttonOnColourId, juce::Colour (0xffd4af37));
        modeBtn[m].setColour (juce::TextButton::textColourOffId, juce::Colour (0xffe8e6e1));
        modeBtn[m].setColour (juce::TextButton::textColourOnId, juce::Colour (0xff14161a));
        modeBtn[m].onClick = [this, m] { setMode (m); };
        addAndMakeVisible (modeBtn[m]);
    }
    {   // content types follow the selected language like every other control
        static const char* contentAr[4] = { "موسيقى", "غناء", "بودكاست", "قرآن (تنظيف فقط)" };
        static const char* contentEn[4] = { "Music", "Vocal", "Podcast", "Quran (cleanup only)" };
        for (int c = 0; c < 4; ++c) contentBox.addItem (tr (contentAr[c], contentEn[c]), c + 1);
        contentBox.setSelectedId (1);
    }
    addAndMakeVisible (contentBox); addAndMakeVisible (pickAudioBtn); addAndMakeVisible (runBtn);
    addAndMakeVisible (modeHint);
    modeHint.setColour (juce::Label::textColourId, juce::Colour (0xffb9b5ad));
    modeHint.setJustificationType (juce::Justification::centredRight);
    chatIn.setJustification (juce::Justification::centredRight);
    chatLog.setJustification (juce::Justification::topRight);
    pickAudioBtn.onClick = [this] {
        if (smokeMode) { ++smokeDialogsSkipped; return; }
        chooser = std::make_unique<juce::FileChooser> (tr ("اختار ملف صوت", "Choose an audio file"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
        chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                              [this] (const juce::FileChooser& fc) {
                                  if (fc.getResult().existsAsFile())
                                  { selectedAudio = fc.getResult(); addChat ("BeatBot", tr ("الملف: ", "File: ") + selectedAudio.getFileName()); }
                              });
    };
    runBtn.onClick = [this] { runMode(); };
    refIn.setTextToShowWhenEmpty (tr ("اسم أغنية أو لينك يوتيوب كمرجع...", "Song name or YouTube link as a reference..."), juce::Colours::grey);
    refIn.setJustification (juce::Justification::centredRight);
    refIn.onReturnKey = [this] { refSend (refIn.getText().trim(), ! refState.isObject() || refState["stage"].toString() == "none"); };
    listenBtn.onClick = [this] {
        if (! proc.isCapturing())
        { proc.startCapture(); listenBtn.setButtonText (tr ("وقّف وحلّل", "Stop and analyze")); addChat ("BeatBot", tr ("بسمع التراك... شغّل الأغنية في الـDAW وبعدين داس وقّف.", "Listening to the track... play the song in the DAW, then press Stop.")); return; }
        auto f = juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("beatbot_capture.wav");
        listenBtn.setButtonText (tr ("استمع على التراك", "Listen on track"));
        if (proc.stopCaptureToFile (f)) analyzeFile (f);
        else addChat ("BeatBot", tr ("مسمعتش صوت كفاية (أقل من ثانية). شغّل التراك في الـDAW وجرب تاني.", "Not enough audio heard (under a second). Play the track in the DAW and try again."));
    };
    addAndMakeVisible (listenBtn);
    refBtn.onClick = [this] { if (screen == 4) { ytPickerSearch(); return; } refIn.onReturnKey(); };
    yesBtn.onClick = [this] { refSend (U ("أيوه"), false); };   // UTF-8: the engine matches these words
    noBtn.onClick  = [this] { refSend (U ("لا"), false); };
    openYtBtn.onClick = [this] { if (refPlay.isObject() && refPlay["url"].toString().isNotEmpty()) juce::URL (refPlay["url"].toString()).launchInDefaultBrowser(); };
    yesBtn.setVisible (false); noBtn.setVisible (false); openYtBtn.setVisible (false);
    refLabel.setColour (juce::Label::textColourId, juce::Colour (0xffd4af37));
    refLabel.setJustificationType (juce::Justification::centredRight);
    for (auto* comp : std::initializer_list<juce::Component*> { &refIn, &refBtn, &yesBtn, &noBtn, &openYtBtn, &refLabel })
        addAndMakeVisible (comp);
    // WebView2 panel is created lazily (ensureYtPanel) the first time a reference
    // video is played: editor open stays fast, and headless hosts (pluginval CI)
    // never spin up a browser control they can't display.
    addChildComponent (settingsBtn);
    settingsBtn.setVisible (true);
    // settings page — matches his approved 5-box mockup; all hidden until the gear opens it
    arabicUi = proc.uiArabic; darkMode = proc.uiDark;
    // pills are LTR-drawn, so options are ordered to LOOK right-to-left like his mockup (selected on the right)
    langPill.setOptions (utf8List ({ "EN", "عربي" }));
    soundPill.setOptions (utf8List ({ "كتابة", "صوت + كتابة" }));
    sizePill.setOptions (utf8List ({ "كبير", "عادي", "صغير" }));
    langPill.setSelected (arabicUi ? 1 : 0);
    soundPill.setSelected (proc.soundVoice ? 1 : 0);
    sizePill.setSelected (2 - proc.uiSize);
    darkSwitch.setOn (proc.uiDark);
    ytSwitch.setOn (proc.ytLearn);
    for (juce::Component* c : std::initializer_list<juce::Component*> { &settingsTitle, &langTitle, &langSub,
            &darkTitle, &darkSub, &soundTitle, &soundSub, &ytTitle, &ytSub, &sizeTitle, &sizeSub,
            &langPill, &soundPill, &sizePill, &darkSwitch, &ytSwitch, &aboutTitle, &creditLabel, &phoneLabel, &portraitComp })
    {
        addChildComponent (*c);
        c->getProperties().set ("settingsComp", true);
    }
    for (auto* l : { &langTitle, &darkTitle, &soundTitle, &ytTitle, &sizeTitle })
    {
        l->setFont (juce::Font (18.0f, juce::Font::bold));
        l->setJustificationType (juce::Justification::centredRight);
    }
    for (auto* l : { &langSub, &darkSub, &soundSub, &ytSub, &sizeSub })
    {
        l->setFont (13.0f);
        l->setJustificationType (juce::Justification::centredRight);
        l->setColour (juce::Label::textColourId, juce::Colours::grey);
    }
    settingsTitle.setFont (juce::Font (24.0f, juce::Font::bold));
    settingsTitle.setJustificationType (juce::Justification::centredRight);
    // home/welcome screen: robot + BEATBOT + his credit; tap anywhere to enter the chat
    robotImage = juce::ImageCache::getFromMemory (BinaryData::robot_png, BinaryData::robot_pngSize);
    robotComp.setImage (robotImage, juce::RectanglePlacement::centred);
    for (juce::Component* c : std::initializer_list<juce::Component*> { &homeLayer, &robotComp, &homeTitle, &homeDesc, &homeCredit, &homePhone, &homeVersion })
    {
        addChildComponent (*c);
        c->getProperties().set ("homeComp", true);
        c->setInterceptsMouseClicks (false, false);
    }
    homeLayer.setInterceptsMouseClicks (true, false);
    homeLayer.onClick = [this] { showScreen (1); };   // home -> choice (confirmed graph)
    homeTitle.setJustificationType (juce::Justification::centred);
    homeTitle.setFont (juce::Font (34.0f, juce::Font::bold));
    homeDesc.setJustificationType (juce::Justification::centred);
    homeDesc.setFont (juce::Font (16.0f));
    homeCredit.setJustificationType (juce::Justification::centred);
    homeCredit.setFont (juce::Font (18.0f, juce::Font::bold));
    homePhone.setJustificationType (juce::Justification::centred);
    homeVersion.setJustificationType (juce::Justification::centred);
    homeVersion.setColour (juce::Label::textColourId, juce::Colours::grey);
    portraitImage = juce::ImageCache::getFromMemory (BinaryData::islam_portrait_png, BinaryData::islam_portrait_pngSize);
    portraitComp.setImage (portraitImage, juce::RectanglePlacement::centred);
    creditLabel.setText (settingsCreditText(), juce::dontSendNotification);
    addChat ("BeatBot", tr ("ازيك يا إسلام، عامل إيه النهارده؟ أنا BeatBot، قولي إيه اللي في دماغك ونبدأ.",
                            "Hey Islam, how are you today? I am BeatBot, tell me what is on your mind and let's start.")
                        + "\n" + creditText());
    phoneLabel.setText (phoneText(), juce::dontSendNotification);
    settingsBtn.onClick = [this] { showSettings (! settingsOpen); };
    langPill.onChange = [this] (int i) { arabicUi = (i == 1); proc.uiArabic = arabicUi; applyTheme(); };
    darkSwitch.onChange = [this] (bool v) { darkMode = v; proc.uiDark = v; applyTheme(); };
    soundPill.onChange = [this] (int i) { proc.soundVoice = (i == 1); };
    ytSwitch.onChange = [this] (bool v) { proc.ytLearn = v; updateRefEnabled(); };
    sizePill.onChange = [this] (int i) {
        proc.uiSize = 2 - i;
        const float scales[3] = { 0.85f, 1.0f, 1.2f };
        setScaleFactor (scales[i]);
        setSize ((int) (960 * scales[i]), (int) (920 * scales[i]));
    };
    applyTheme();
    updateRefEnabled();
    updateVisibility();          // home screen covers the main UI until the first tap
    modeBtn[3].setToggleState (true, juce::dontSendNotification);
    setMode (3);
    startTimerHz (4);
}

juce::File MixElDabbahEditor::outputRoot() const
{
    return juce::File::getSpecialLocation (juce::File::userDocumentsDirectory).getChildFile ("BeatBot");
}

juce::String MixElDabbahEditor::modeHintText (int m) const
{
    const juce::String hints[4] = {
        tr ("ابعت فكرتك في الشات (المقام والنغمة)، هعملك 3 أشكال من غير مطرب، وتختار.",
            "Send your idea in the chat (maqam and key), I will make 3 drafts without a singer, and you pick."),
        tr ("اختار ملف الصوت وداس شغّل. بالبلجنز اللي عندك بس.",
            "Pick the audio file and press Run. Your installed plugins only."),
        tr ("اختار نوع المحتوى وملف الصوت وداس شغّل (تنظيف وضبط مستوى).",
            "Pick the content type and audio file, then press Run (cleanup and level matching)."),
        tr ("ابعت فكرتك في الشات، تختار الشكل، وبعدها بيكمل ميكس وماستر لوحده.",
            "Send your idea in the chat, pick the draft, then it continues with mix and master on its own.") };
    return hints[juce::jlimit (0, 3, m)];
}

void MixElDabbahEditor::setMode (int m)
{
    const bool changed = (m != mode);
    mode = m;
    flowState = juce::var();                 // a new mode starts a fresh chat flow
    currentProposal = juce::var();
    const bool audioMode = (m == 1 || m == 2);
    contentBox.setVisible (m == 2 || m == 0 || m == 3);
    pickAudioBtn.setVisible (audioMode);
    runBtn.setVisible (audioMode);
    modeHint.setText (modeHintText (m), juce::dontSendNotification);
    if (changed) addChat ("BeatBot", modeHintText (m));   // only on a real mode switch: no duplicate lines when settings closes
    resized();
}

void MixElDabbahEditor::showRunResult (const juce::var& r)
{
    if (! static_cast<bool> (r.getProperty ("ok", false)))
    { addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }
    if (auto* steps = r["steps"].getArray())
        for (auto& s : *steps)
            addChat ("BeatBot", s["step"].toString() + ": " + s["status"].toString()
                                      + (s.hasProperty ("why") && s["why"].toString().isNotEmpty() ? " (" + s["why"].toString() + ")" : ""));
    if (auto* f = r["files"].getDynamicObject())
        for (auto& p : f->getProperties())
            addChat ("BeatBot", tr ("ملف: ", "File: ") + p.value.toString());
}

void MixElDabbahEditor::runMode()
{
    if (! selectedAudio.existsAsFile())
    { addChat ("BeatBot", tr ("اختار ملف الصوت الأول.", "Pick the audio file first.")); return; }
    static const char* modeIds[4] = { "arrange", "mix_master", "sound_eng", "full" };
    static const char* contentIds[4] = { "music", "vocal", "podcast", "quran" };
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "run");
    o->setProperty ("mode", modeIds[mode]);
    o->setProperty ("content", mode == 2 ? contentIds[juce::jlimit (0, 3, contentBox.getSelectedId() - 1)] : "music");
    o->setProperty ("audio", selectedAudio.getFullPathName());
    o->setProperty ("out", outputRoot().getChildFile (selectedAudio.getFileNameWithoutExtension() + "_" + modeIds[mode]).getFullPathName());
    addChat ("BeatBot", tr ("شغّال... (ممكن ياخد وقت)", "Running... (can take a while)"));
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) { showRunResult (r); });
}

void MixElDabbahEditor::refSend (const juce::String& text, bool asQuery)
{
    if (text.isEmpty()) return;
    if (! proc.ytLearn)   // تعلّم من يوتيوب toggle gates the whole reference feature
    { addChat ("BeatBot", tr ("تعلّم من يوتيوب مقفول من الإعدادات", "YouTube learning is off in Settings")); return; }
    addChat (tr ("انت", "You"), text);
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "ref");
    if (asQuery) o->setProperty ("query", text); else o->setProperty ("text", text);
    if (refState.isObject()) o->setProperty ("state", refState);
    refIn.clear();
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) {
        if (! static_cast<bool> (r.getProperty ("ok", false)))
        { addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }
        showRefReply (r);
    });
}

void MixElDabbahEditor::showRefReply (const juce::var& r)
{
    refState = r["state"];
    addChat ("BeatBot", r["reply_ar"].toString());
    const auto action = r.getProperty ("action", "").toString();
    const bool confirming = refState["stage"].toString() == "confirm";
    if (r.hasProperty ("play") && r["play"].isObject())
    {
        refPlay = r["play"];
        refLabel.setText (refPlay["title"].toString(), juce::dontSendNotification);
       #if JUCE_WEB_BROWSER
        ensureYtPanel();
        if (ytPanel != nullptr && refPlay["url"].toString().isNotEmpty()) ytPanel->goToURL (refPlay["url"].toString());   // watch page, not /embed (embed can refuse without a referrer)
       #endif
    }
    if (action == "confirmed") { confirmedRef = r["reference"]; refLabel.setText (tr ("المرجع: ", "Reference: ") + confirmedRef["title"].toString(), juce::dontSendNotification); }
    yesBtn.setVisible (confirming); noBtn.setVisible (confirming);
    openYtBtn.setVisible (refPlay.isObject() && refPlay["url"].toString().isNotEmpty());
    resized();
}

void MixElDabbahEditor::showFlowReply (const juce::var& r)
{
    flowState = r["state"];
    addChat ("BeatBot", r["reply_ar"].toString());
    const auto action = r.getProperty ("action", "").toString();
    if (action == "options")
        if (auto* opts = flowState["options"].getArray())
            for (auto& op : *opts)
                addChat ("BeatBot", tr ("شكل ", "Draft ") + op["n"].toString() + " (" + op["bpm"].toString() + " BPM): " + op["dir"].toString());
    if (action == "mix_master" && r.hasProperty ("manifest"))
    {
        auto man = r["manifest"];
        if (man.hasProperty ("mix")) addChat ("BeatBot", tr ("الميكس: ", "The mix: ") + man["mix"].toString());
        if (auto* miss = man["missing"].getArray())
            for (auto& m : *miss) addChat ("BeatBot", tr ("ناقص: ", "Missing: ") + m["role"].toString() + " - " + m["why"].toString());
        if (auto* recs = man["recommendations"].getArray())
            for (auto& rc : *recs) addChat ("BeatBot", rc["text_ar"].toString());
    }
}

void MixElDabbahEditor::addChat (const juce::String& who, const juce::String& text)
{
    chatLog.moveCaretToEnd();
    chatLog.insertTextAtCaret (who + ": " + text + "\n");
    if (who == "BeatBot" && proc.soundVoice) proc.playChime();   // الصوت = صوت + كتابة: audible reply signal
}

void MixElDabbahEditor::sendChat()
{
    auto text = chatIn.getText().trim();
    if (text.isEmpty()) return;
    chatIn.clear();
    addChat (tr ("انت", "You"), text);
    if (mode == 0 || mode == 3)
    {
        auto* f = new juce::DynamicObject();
        f->setProperty ("cmd", "flow");
        f->setProperty ("text", text);
        if (flowState.isObject()) f->setProperty ("state", flowState);
        f->setProperty ("out", outputRoot().getChildFile ("arrangement").getFullPathName());
        f->setProperty ("allow_mix", mode == 3);
        f->setProperty ("auto_mix", mode == 3);
        proc.sidecar->send (juce::var (f), [this] (const juce::var& r) {
            if (! static_cast<bool> (r.getProperty ("ok", false)))
            { addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }
            showFlowReply (r);
        });
        return;
    }
    auto* o = new juce::DynamicObject();
    // while a proposal is open, the text is feedback on it; otherwise it is a normal chat turn
    if (currentProposal.isObject())
    { o->setProperty ("cmd", "reply"); o->setProperty ("proposal", currentProposal); }
    else o->setProperty ("cmd", "chat");
    o->setProperty ("text", text);
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) {
        if (! static_cast<bool> (r.getProperty ("ok", false)))
        { addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }
        if (r.hasProperty ("proposal"))
        {
            currentProposal = r["proposal"];
            if (currentProposal.getProperty ("status", "") .toString() == "approved") currentProposal = juce::var();
        }
        addChat ("BeatBot", r.hasProperty ("text_ar") ? r["text_ar"].toString() : r.getProperty ("reply_ar", "").toString());
    });
}

void MixElDabbahEditor::analyzeFile (const juce::File& f)
{
    addChat ("BeatBot", tr ("بحلل: ", "Analyzing: ") + f.getFileName() + tr (" ... (ممكن ياخد وقت)", " ... (can take a while)"));
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "listen");
    o->setProperty ("fast", true);
    o->setProperty ("arabic_only", true);
    o->setProperty ("audio", f.getFullPathName());
    o->setProperty ("out", juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("mixeldabbah_listen").getFullPathName());
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) {
        if (! static_cast<bool> (r.getProperty ("ok", false)))
        { addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }
        auto rep = r["report"];
        if (static_cast<bool> (rep.getProperty ("ok_maqam", false)))
            proc.lastAnalysis = rep["maqam"].toString() + " / " + rep["root"].toString();
        else
            proc.lastAnalysis = tr ("مش متأكد", "Not sure");
        addChat ("BeatBot", r["text_ar"].toString());
    });
}

void MixElDabbahEditor::timerCallback()
{
    if (proc.lastAnalysis.isNotEmpty())
        analysisLabel.setText (arabicUi ? proc.lastAnalysis + tr (" :المقام", " :Maqam")
                                        : tr ("المقام: ", "Maqam: ") + proc.lastAnalysis, juce::dontSendNotification);
}

// Credit text is the user's own wording, verbatim. Do not edit without his say-so.
juce::String MixElDabbahEditor::uiTestState() const
{
    juce::String st;
    st << "screen=" << screen << " settings=" << (int) settingsOpen << " home=" << (int) homeOpen
       << " mode=" << mode << " ytSel=" << ytSelected << " needs=";
    for (int i = 0; i < 4; ++i) st << (int) needSel[i];
    return st;
}

juce::String MixElDabbahEditor::greetingText() { return juce::String (juce::CharPointer_UTF8 ("\xD8\xA7\xD8\xB2\xD9\x8A\xD9\x83\x20\xD9\x8A\xD8\xA7\x20\xD8\xA5\xD8\xB3\xD9\x84\xD8\xA7\xD9\x85\xD8\x8C\x20\xD8\xB9\xD8\xA7\xD9\x85\xD9\x84\x20\xD8\xA5\xD9\x8A\xD9\x87\x20\xD8\xA7\xD9\x84\xD9\x86\xD9\x87\xD8\xA7\xD8\xB1\xD8\xAF\xD9\x87\xD8\x9F\x20\xD8\xA3\xD9\x86\xD8\xA7\x20\x42\x65\x61\x74\x42\x6F\x74\xD8\x8C\x20\xD9\x82\xD9\x88\xD9\x84\xD9\x8A\x20\xD8\xA5\xD9\x8A\xD9\x87\x20\xD8\xA7\xD9\x84\xD9\x84\xD9\x8A\x20\xD9\x81\xD9\x8A\x20\xD8\xAF\xD9\x85\xD8\xA7\xD8\xBA\xD9\x83\x20\xD9\x88\xD9\x86\xD8\xA8\xD8\xAF\xD8\xA3\x2E")); }
juce::String MixElDabbahEditor::creditText() { return juce::String (juce::CharPointer_UTF8 ("\xD8\xAA\xD9\x85\x20\xD8\xAA\xD8\xB7\xD9\x88\xD9\x8A\xD8\xB1\xD9\x8A\x20\xD9\x85\xD9\x86\x20\xD8\xA7\xD9\x84\xD9\x85\xD9\x87\xD9\x86\xD8\xAF\xD8\xB3\x20\xD8\xA7\xD8\xB3\xD9\x84\xD8\xA7\xD9\x85\x20\xD8\xAF\xD8\xA8\xD8\xA7\xD8\xAD")); }
juce::String MixElDabbahEditor::phoneText() { return juce::String (juce::CharPointer_UTF8 ("\xD9\x84\xD9\x84\xD8\xAA\xD9\x88\xD8\xA7\xD8\xB5\xD9\x84\x20")) + "01091103633"; }
juce::String MixElDabbahEditor::settingsCreditText() { return juce::String (juce::CharPointer_UTF8 ("\xD8\xAA\xD9\x85\x20\xD8\xAA\xD8\xB7\xD9\x88\xD9\x8A\xD8\xB1\x20\xD9\x85\xD9\x86\x20\xD8\xA7\xD8\xB3\xD9\x84\xD8\xA7\xD9\x85\x20\xD8\xAF\xD8\xA8\xD8\xA7\xD8\xAD")); }

void MixElDabbahEditor::updateVisibility()
{
    for (auto* c : getChildren())
    {
        if (c == &settingsBtn) { c->setVisible (true); continue; }
        if (c->getProperties().getWithDefault ("settingsComp", false))
            c->setVisible (settingsOpen);
        else if (c->getProperties().getWithDefault ("homeComp", false))
            c->setVisible (homeOpen && ! settingsOpen);
        else if (c == &refIn || c == &refBtn)
            c->setVisible (! settingsOpen && ! homeOpen && (screen == 4 || screen == 9));
        else
            c->setVisible (! settingsOpen && ! homeOpen && screen == 9 && c->getProperties().getWithDefault ("hiddenByMode", true));
    }
}

void MixElDabbahEditor::showSettings (bool open)
{
    settingsOpen = open;
    if (! open) setMode (mode);              // restore the mode's own controls
    updateVisibility();
    resized(); repaint();
}

void MixElDabbahEditor::showHome (bool open)
{
    homeOpen = open;
    if (! open) setMode (mode);              // reveal the chat/main UI behind the home screen
    updateVisibility();
    resized(); repaint();
}

void MixElDabbahEditor::updateRefEnabled()
{
    const bool on = proc.ytLearn;
    for (juce::Component* c : std::initializer_list<juce::Component*> { &refIn, &refBtn, &yesBtn, &noBtn, &openYtBtn })
        c->setEnabled (on);
}

void MixElDabbahEditor::applyTheme()
{
    settingsTitle.setText (tr ("الإعدادات", "Settings"), juce::dontSendNotification);
    langTitle.setText (tr ("اللغة", "Language"), juce::dontSendNotification);
    langSub.setText (tr ("لغة الكلام والشات", "Speech and chat language"), juce::dontSendNotification);
    darkTitle.setText (tr ("الشكل الغامق", "Dark mode"), juce::dontSendNotification);
    darkSub.setText (tr ("أسود وأبيض مريح للعين", "Easy-on-the-eye black and white"), juce::dontSendNotification);
    soundTitle.setText (tr ("الصوت", "Sound"), juce::dontSendNotification);
    soundSub.setText (tr ("الشات صوتي ولا كتابة", "Voice chat or typing"), juce::dontSendNotification);
    ytTitle.setText (tr ("تعلّم من يوتيوب", "Learn from YouTube"), juce::dontSendNotification);
    ytSub.setText (tr ("بيشتغل على جهازك بس، من غير ما يبعت حاجة برّه", "Runs on your device only, sends nothing out"), juce::dontSendNotification);
    sizeTitle.setText (tr ("حجم نافذة البرنامج", "Window size"), juce::dontSendNotification);
    sizeSub.setText (tr ("تكبير واجهة البرنامج فى الـDAW", "Scale the plugin UI in the DAW"), juce::dontSendNotification);
    aboutTitle.setText (tr ("حول", "About"), juce::dontSendNotification);
    homeTitle.setText ("BEATBOT", juce::dontSendNotification);
    homeDesc.setText (tr ("مساعدك الصوتي في الاستوديو: يسمع صوتك، يوزّعلك المقام، يوزّعلك موسيقى،\nويمكس ويماستر بالبلجنز اللي عندك.", "Your studio assistant: hears you, arranges your maqam,\nmixes and masters with your plugins."), juce::dontSendNotification);
    homeCredit.setText (tr ("تم تطويري من المهندس اسلام دباح", "Developed by Eng. Islam Dabbah"), juce::dontSendNotification);
    homePhone.setText ("01091103633", juce::dontSendNotification);
    homeVersion.setText ("BeatBot v1.0", juce::dontSendNotification);
    // every switchable control follows the selected language (his acceptance bar, Dec 3 FL run)
    generateBtn.setButtonText (tr ("توليد", "Generate"));
    sendBtn.setButtonText (tr ("ابعت", "Send"));
    analyzeBtn.setButtonText (tr ("حلّل ملف صوت", "Analyze audio"));
    pickAudioBtn.setButtonText (tr ("اختار ملف الصوت", "Pick audio"));
    runBtn.setButtonText (tr ("شغّل", "Run"));
    listenBtn.setButtonText (proc.isCapturing() ? tr ("وقّف وحلّل", "Stop and analyze")
                                                : tr ("استمع على التراك", "Listen on track"));
    refBtn.setButtonText (tr ("ابحث عن مرجع", "Find reference"));
    yesBtn.setButtonText (tr ("أيوه", "Yes"));
    noBtn.setButtonText (tr ("لا", "No"));
    openYtBtn.setButtonText (tr ("افتح في يوتيوب", "Open in YouTube"));
    {
        static const char* modeNamesAr[4] = { "توزيع فقط", "ميكس وماستر", "هندسة صوت", "السلسلة كلها" };
        static const char* modeNamesEn[4] = { "Arrange", "Mix+Master", "Sound Eng", "Full chain" };
        for (int m = 0; m < 4; ++m) modeBtn[m].setButtonText (tr (modeNamesAr[m], modeNamesEn[m]));
        static const char* contentAr[4] = { "موسيقى", "غناء", "بودكاست", "قرآن (تنظيف فقط)" };
        static const char* contentEn[4] = { "Music", "Vocal", "Podcast", "Quran (cleanup only)" };
        const int sel = contentBox.getSelectedId();
        contentBox.clear (juce::dontSendNotification);
        for (int c = 0; c < 4; ++c) contentBox.addItem (tr (contentAr[c], contentEn[c]), c + 1);
        contentBox.setSelectedId (sel > 0 ? sel : 1, juce::dontSendNotification);
        static const char* rhythmAr[4] = { "مقسوم", "صعيدي", "بلدي", "واحدة" };
        static const char* rhythmEn[4] = { "Maqsum", "Saidi", "Baladi", "Wahda" };
        const int rsel = rhythmBox.getSelectedId();
        rhythmBox.clear (juce::dontSendNotification);
        for (int r2 = 0; r2 < 4; ++r2) rhythmBox.addItem (tr (rhythmAr[r2], rhythmEn[r2]), r2 + 1);
        rhythmBox.setSelectedId (rsel > 0 ? rsel : 1, juce::dontSendNotification);
        soundPill.setOptions (arabicUi ? utf8List ({ "كتابة", "صوت + كتابة" })
                                       : juce::StringArray { "Typing", "Voice + typing" });
        sizePill.setOptions (arabicUi ? utf8List ({ "كبير", "عادي", "صغير" })
                                      : juce::StringArray { "Large", "Normal", "Small" });
        chatIn.setTextToShowWhenEmpty (tr ("اكتب أو الصق هنا...", "Type or paste here..."), juce::Colours::grey);
        refIn.setTextToShowWhenEmpty (tr ("اسم أغنية أو لينك يوتيوب كمرجع...", "Song name or YouTube link as a reference..."), juce::Colours::grey);
        modeHint.setText (modeHintText (mode), juce::dontSendNotification);
    }
    const auto fg = darkMode ? juce::Colours::white : juce::Colours::black;
    const auto bg = darkMode ? juce::Colour (0xff000000) : juce::Colour (0xffffffff);
    for (auto* c : getChildren())
    {
        if (auto* l = dynamic_cast<juce::Label*> (c)) l->setColour (juce::Label::textColourId, fg);
        if (auto* b = dynamic_cast<juce::TextButton*> (c))
        {
            b->setColour (juce::TextButton::buttonColourId, darkMode ? juce::Colour (0xff1a1a1a) : juce::Colour (0xffeeeeee));
            b->setColour (juce::TextButton::buttonOnColourId, fg);
            b->setColour (juce::TextButton::textColourOffId, fg);
            b->setColour (juce::TextButton::textColourOnId, bg);
        }
    }
    for (auto* l : { &langSub, &darkSub, &soundSub, &ytSub, &sizeSub })   // subtitles stay muted in both themes
        l->setColour (juce::Label::textColourId, juce::Colours::grey);
    repaint();
}

static void paintPortraitFrame (juce::Graphics& g, const juce::ImageComponent& comp)
{
    if (! comp.isVisible() || comp.getHeight() < 24) return;   // hidden when the About box is too short
    g.setColour (juce::Colour (0xffd4af37));
    g.drawRoundedRectangle (comp.getBounds().toFloat().expanded (4.0f), 12.0f, 3.0f);
}

void MixElDabbahEditor::paint (juce::Graphics& g)
{
    g.fillAll (darkMode ? juce::Colour (0xff000000) : juce::Colour (0xffffffff));
    g.setColour (darkMode ? juce::Colours::white : juce::Colours::black);
    g.setFont (24.0f);
    g.drawText ("BeatBot", 20, 10, 200, 36, juce::Justification::centredLeft);   // mockups: logo top-left, gear top-right
    if (settingsOpen)
    {
        for (const auto& cb : cardBounds)
            if (! cb.isEmpty())
            {
                g.setColour (juce::Colour (0xff14161a));
                g.fillRoundedRectangle (cb.toFloat(), 14.0f);
                g.setColour (juce::Colour (0xff2a2d33));
                g.drawRoundedRectangle (cb.toFloat().reduced (0.5f), 14.0f, 1.0f);
            }
        if (! aboutBoxBounds.isEmpty())
        {
            g.setColour (juce::Colour (0xff14161a));
            g.fillRoundedRectangle (aboutBoxBounds.toFloat(), 14.0f);
            g.setColour (juce::Colour (0xffd4af37).withAlpha (0.65f));
            g.drawRoundedRectangle (aboutBoxBounds.toFloat(), 14.0f, 2.0f);
            paintPortraitFrame (g, portraitComp);
        }
    }
    if (! settingsOpen && ! homeOpen && screen >= 1 && screen <= 8)
        paintScreens (g);   // confirmed screen flow, paint-drawn with hit zones
}

void MixElDabbahEditor::resized()
{
    settingsBtn.setBounds (getWidth() - 56, 10, 40, 32);
    if (homeOpen)
    {
        homeLayer.setBounds (getLocalBounds());
        auto h = getLocalBounds().reduced (40);
        h.removeFromTop (56);                    // header: BEATBOT left, gear right
        auto col = h.withSizeKeepingCentre (juce::jmin (h.getWidth(), 720), h.getHeight());
        const int rh = juce::jmin (230, col.getHeight() * 32 / 100);
        robotComp.setBounds (col.removeFromTop (rh + 8).withSizeKeepingCentre (rh * robotImage.getWidth() / juce::jmax (1, robotImage.getHeight()), rh));
        homeTitle.setBounds (col.removeFromTop (54));
        homeDesc.setBounds (col.removeFromTop (64));
        col.removeFromTop (12);
        homeCredit.setBounds (col.removeFromTop (30));
        homePhone.setBounds (col.removeFromTop (26));
        homeVersion.setBounds (getLocalBounds().removeFromBottom (30));
        return;
    }
    if (settingsOpen)
    {
        // adaptive layout: the About box is pinned to the bottom and the cards
        // share what remains, with row heights that shrink so nothing overlaps
        // at small DAW-hosted window sizes (his Dec 3 FL Studio run showed the
        // rows piling onto the About box at the hosted size).
        auto s = getLocalBounds().reduced (juce::jmin (48, juce::jmax (14, getWidth() / 14)),
                                           juce::jmin (48, juce::jmax (14, getHeight() / 14)));
        s.removeFromTop (56);                                   // header: BeatBot left, gear right
        settingsTitle.setBounds (s.removeFromTop (juce::jlimit (34, 48, s.getHeight() / 10)));
        s.removeFromTop (8);
        const int aboutH = juce::jlimit (108, 200, s.getHeight() * 34 / 100);
        auto aboutArea = s.removeFromBottom (aboutH).reduced (0, 4);
        auto cardArea = s;
        const int gap  = juce::jlimit (4, 10, cardArea.getHeight() / 40);
        const int rowH = juce::jlimit (30, 64, (cardArea.getHeight() - 3 * gap - 18) / 5);
        auto layoutRow = [rowH] (juce::Rectangle<int>& card, juce::Component& ctl, int ctlW,
                                 juce::Label& title, juce::Label& sub)
        {
            auto row = card.removeFromTop (rowH);
            auto inner = row.reduced (14, 4);
            ctl.setBounds (inner.removeFromLeft (ctlW).withSizeKeepingCentre (ctlW, juce::jmin (36, rowH - 10)));
            title.setBounds (inner.removeFromTop (juce::jmin (26, rowH - 12)));
            sub.setBounds (inner);
        };
        cardBounds[0] = cardArea.removeFromTop (2 * rowH + 6); cardArea.removeFromTop (gap);
        {
            auto c0 = cardBounds[0];
            layoutRow (c0, langPill, 150, langTitle, langSub);
            layoutRow (c0, darkSwitch, 64, darkTitle, darkSub);
        }
        cardBounds[1] = cardArea.removeFromTop (2 * rowH + 6); cardArea.removeFromTop (gap);
        {
            auto c1 = cardBounds[1];
            layoutRow (c1, soundPill, 190, soundTitle, soundSub);
            layoutRow (c1, ytSwitch, 64, ytTitle, ytSub);
        }
        cardBounds[2] = cardArea.removeFromTop (rowH + 6);
        {
            auto c2 = cardBounds[2];
            layoutRow (c2, sizePill, 230, sizeTitle, sizeSub);
        }
        aboutBoxBounds = aboutArea;
        {
            auto inner = aboutArea.reduced (12);
            aboutTitle.setBounds (inner.removeFromTop (22));
            const int pw = juce::jmin (inner.getWidth(), 120);
            const int ph = juce::jmax (0, juce::jmin (pw * portraitImage.getHeight() / juce::jmax (1, portraitImage.getWidth()),
                                                      inner.getHeight() - 78));
            if (ph >= 24) portraitComp.setBounds (inner.removeFromTop (ph + 6).withSizeKeepingCentre (pw, ph));
            else          portraitComp.setBounds (0, 0, 0, 0);
            creditLabel.setBounds (inner.removeFromTop (26));
            phoneLabel.setBounds (inner.removeFromTop (22));
        }
        return;
    }
    if (! settingsOpen && ! homeOpen && screen == 4)
    {
        auto area4 = getLocalBounds().withTrimmedTop (90).reduced (48, 24);
        const float fs = juce::jlimit (0.62f, 1.0f, juce::jmin (getWidth() / 960.0f, getHeight() / 920.0f) * 1.15f);
        area4.removeFromTop ((int) (40 * fs + 8));
        auto srow = area4.removeFromTop (36);
        refBtn.setBounds (srow.removeFromRight (160));
        srow.removeFromRight (8);
        refIn.setBounds (srow);
        return;
    }
    auto r = getLocalBounds().reduced (20);
    r.removeFromTop (50);
    // rows shrink proportionally at short window heights so the chat log never
    // goes negative and controls never overlap (small DAW-hosted windows)
    const float k = juce::jmin (1.0f, (float) juce::jmax (120, r.getHeight() - 64) / 472.0f);   // keeps the chat log >= ~20px and every row inside the window
    auto rh = [k] (int h) { return juce::jmax (4, (int) (h * k)); };
    {
        auto row = r.removeFromTop (rh (40));
        const int w = row.getWidth() / 4;
        for (int m = 0; m < 4; ++m) modeBtn[m].setBounds (row.removeFromLeft (w).reduced (3));
    }
    {
        auto row = r.removeFromTop (rh (36));
        contentBox.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        pickAudioBtn.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        listenBtn.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        runBtn.setBounds (row.removeFromLeft (140));
    }
    modeHint.setBounds (r.removeFromTop (rh (28)));
    {
        auto row = r.removeFromTop (rh (36));
        refBtn.setBounds (row.removeFromRight (190));
        row.removeFromRight (6);
        // hidden buttons must not consume width (the yes/no pair left a dead gap on the YouTube picker)
        if (noBtn.isVisible())  { noBtn.setBounds (row.removeFromRight (70));  row.removeFromRight (6); }
        if (yesBtn.isVisible()) { yesBtn.setBounds (row.removeFromRight (70)); row.removeFromRight (6); }
        if (openYtBtn.isVisible()) { openYtBtn.setBounds (row.removeFromLeft (150)); row.removeFromLeft (6); }
        refIn.setBounds (row);
        refLabel.setBounds (r.removeFromTop (rh (24)));
       #if JUCE_WEB_BROWSER
        if (ytPanel != nullptr && ytPanel->isVisible()) ytPanel->setBounds (r.removeFromTop (rh (150)));
       #endif
    }
    r.removeFromTop (rh (8));
    maqamBox.setBounds (r.removeFromTop (rh (36)).removeFromLeft (220));
    r.removeFromTop (rh (8));
    rootBox.setBounds (r.removeFromTop (rh (36)).removeFromLeft (220));
    r.removeFromTop (rh (8));
    rhythmBox.setBounds (r.removeFromTop (rh (36)).removeFromLeft (220));
    r.removeFromTop (rh (12));
    generateBtn.setBounds (r.removeFromTop (rh (44)).removeFromLeft (220));
    r.removeFromTop (rh (12));
    dragLabel.setBounds (r.removeFromTop (rh (60)));
    analysisLabel.setBounds (r.removeFromTop (rh (40)));
    r.removeFromTop (rh (8));
    auto bottom = r.removeFromBottom (40);
    sendBtn.setBounds (bottom.removeFromRight (120));
    analyzeBtn.setBounds (bottom.removeFromRight (240));
    chatIn.setBounds (bottom);
    r.removeFromBottom (8);
    chatLog.setBounds (r);
}

#if JUCE_WEB_BROWSER
void MixElDabbahEditor::ensureYtPanel()
{
    if (ytPanel == nullptr)
    {
        using WB = juce::WebBrowserComponent;
        auto data = juce::File::getSpecialLocation (juce::File::commonApplicationDataDirectory).getChildFile ("BeatBot").getChildFile ("webview");
        data.createDirectory();
        ytPanel = std::make_unique<WB> (WB::Options{}
                                            .withBackend (WB::Options::Backend::webview2)
                                            .withWinWebView2Options (WB::Options::WinWebView2{}.withUserDataFolder (data)));
        addAndMakeVisible (*ytPanel);
    }
}
#endif

// ================= confirmed screen flow (screens 1-8, paint-drawn + hit zones) =================
// Layout follows his approved mockups/renders. Arabic is drawn with drawFittedText; the OS text
// layout (DirectWrite on Windows) handles shaping and RTL. VISUAL LAYOUT IS UNTESTED until the
// Windows build renders it; the navigation logic mirrors the tested engine flow.

void MixElDabbahEditor::showScreen (int s)
{
    screen = juce::jlimit (0, 9, s);
    homeOpen = (screen == 0);
    updateVisibility();
    resized();
    repaint();
}

void MixElDabbahEditor::mouseUp (const juce::MouseEvent& e)
{
    juce::AudioProcessorEditor::mouseUp (e);
    if (settingsOpen || homeOpen || screen < 1 || screen > 8) return;
    for (int i = hitRects.size() - 1; i >= 0; --i)
        if (hitRects[i].contains (e.getPosition()) && hitActions[i] != nullptr)
        { hitActions[i](); return; }
}

void MixElDabbahEditor::computePlan()
{
    // display lines only; the engine's adaptive planner owns the real plan (stageflow, tested)
    planLines.clear();
    if (needSel[3]) planLines.add (tr ("هندسة صوت: تنضيف + إصلاح كليبينج + تصحيح النغمات النشاز",
                                       "Sound engineering: cleanup + clipping repair + off-key note correction"));
    if (needSel[2]) planLines.add (tr ("توزيع: بناء التراكت على المقام", "Arrangement: building the tracks on the maqam"));
    if (needSel[0]) planLines.add (tr ("ميكس", "Mix"));
    if (needSel[1]) planLines.add (tr ("ماستر", "Master"));
    if (planLines.isEmpty()) planLines.add (tr ("هسألك في الشات ونظبطها واحدة واحدة",
                                                "I will ask you in the chat and we set it up step by step"));
}

void MixElDabbahEditor::pickReferenceFile()
{
    if (smokeMode) { ++smokeDialogsSkipped; return; }   // headless: an OS dialog would block the harness
    chooser = std::make_unique<juce::FileChooser> (tr ("اختار الأغنية المرجعية", "Choose the reference song"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
    chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                          [this] (const juce::FileChooser& fc)
                          {
                              if (fc.getResult().existsAsFile()) pickedReference = fc.getResult();
                              showScreen (5);
                          });
}

void MixElDabbahEditor::pickInputFile()
{
    if (smokeMode) { ++smokeDialogsSkipped; return; }   // headless: an OS dialog would block the harness
    chooser = std::make_unique<juce::FileChooser> (tr ("اختار الأغنية من الجهاز", "Choose the song from your device"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
    chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                          [this] (const juce::FileChooser& fc)
                          {
                              if (fc.getResult().existsAsFile())
                              { pickedInput = fc.getResult(); selectedAudio = pickedInput; startRun(); }
                          });
}

void MixElDabbahEditor::ytPickerSearch()
{
    const auto q = refIn.getText().trim();
    if (q.isEmpty()) return;
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "yt_search");
    o->setProperty ("query", q);
    o->setProperty ("n", 6);
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r)
    {
        if (static_cast<bool> (r.getProperty ("ok", false)))
        { refResults = r["results"]; ytSelected = -1; repaint(); }
    });
}

void MixElDabbahEditor::startRun()
{
    progressTitle = tr ("بيسمع صوتك…", "Listening to your voice...");
    progressSub = tr ("التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف",
                      "The analysis detects the maqam and key, then the repair runs until the voice is clean");
    detectedBpm = 0.0;
    detectedDurationSec = 0.0;
    detectedSections = juce::var();
    maqamUncertain = false;
    maqamWarning = "";
    const uint32_t tok = ++activeRunToken;
    showScreen (6);   // analysis + repair progress
    juce::File f = pickedInput.existsAsFile() ? pickedInput : selectedAudio;
    if (! f.existsAsFile())   // "من الـDAW": the capture file written by the processor
        f = juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("beatbot_capture.wav");
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "listen");
    o->setProperty ("fast", true);
    o->setProperty ("arabic_only", true);
    o->setProperty ("audio", f.getFullPathName());
    o->setProperty ("out", juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("beatbot_listen").getFullPathName());
    proc.sidecar->send (juce::var (o), [this, tok] (const juce::var& r)
    {
        if (tok != activeRunToken) return;
        if (static_cast<bool> (r.getProperty ("ok", false)) && r.hasProperty ("report"))
        {
            auto rep = r["report"];
            detectedBpm = (double) rep.getProperty ("bpm", 0.0);
            detectedDurationSec = (double) rep.getProperty ("duration_s", 0.0);
            detectedSections = rep.getProperty ("sections", juce::var());
            const bool okMq = static_cast<bool> (rep.getProperty ("ok_maqam", true));
            const auto mq = rep["maqam"].toString();
            const auto rt = rep["root"].toString();
            if (okMq && mq.isNotEmpty() && rt.isNotEmpty())
            {
                detectedMaqam = mq;
                detectedRoot  = rt;
                maqamUncertain = false;
            }
            else
            {
                detectedMaqam = tr ("مش متأكد", "Not sure");
                detectedRoot  = "";
                maqamUncertain = true;
                if (auto* warns = rep["warnings"].getArray())
                    if (warns->size() > 0)
                        maqamWarning = (*warns)[0].toString();
                if (maqamWarning.isEmpty())
                    maqamWarning = tr ("التحليل ما اتأكدش من المقام، ارجع جرّب ملف أوضح أو اختار من الشات.",
                                       "Maqam could not be confirmed; try a clearer file or pick in chat.");
            }
        }
        else
        {
            detectedMaqam = tr ("مش متأكد", "Not sure");
            detectedRoot = "";
            maqamUncertain = true;
            maqamWarning = r.getProperty ("error", juce::var ("")).toString();
        }
        showScreen (7);   // his maqam/autotune confirm gate
    });
}

void MixElDabbahEditor::runArrangement()
{
    if (maqamUncertain || detectedMaqam.isEmpty() || detectedRoot.isEmpty())
    {
        addChat ("BeatBot", maqamWarning.isNotEmpty() ? maqamWarning
                                                      : tr ("لازم نتأكد من المقام الأول قبل ما نوزّع. اكتبلي المقام في الشات.",
                                                            "Please confirm the maqam first before arranging. Tell me the maqam in chat."));
        showScreen (9);
        return;
    }
    progressTitle = tr ("بيبني التوزيع…", "Building the arrangement...");
    progressSub = tr ("المحرك بيرتب المراحل وبيراجع شغله لحد ما التراكت تجهز",
                      "The engine orders the stages and reviews its work until the tracks are ready");
    planLines.clear();
    tracksStatus = "";
    const uint32_t tok = ++activeRunToken;
    showScreen (6);
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "flow_deliver");
    o->setProperty ("maqam", detectedMaqam);
    o->setProperty ("root", detectedRoot);
    if (detectedBpm > 0.0) o->setProperty ("bpm", detectedBpm);
    if (detectedDurationSec > 0.0) o->setProperty ("duration_s", detectedDurationSec);
    if (detectedSections.isArray()) o->setProperty ("sections", detectedSections);
    o->setProperty ("allow_drum_fallback", true);
    o->setProperty ("scan_system_kits", true);
    juce::File f = pickedInput.existsAsFile() ? pickedInput : selectedAudio;
    if (f.existsAsFile()) o->setProperty ("vocal", f.getFullPathName());
    o->setProperty ("out", juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("beatbot_deliver").getFullPathName());
    proc.sidecar->send (juce::var (o), [this, tok] (const juce::var& r)
    {
        if (tok != activeRunToken) return;
        trackLines.clear();
        if (static_cast<bool> (r.getProperty ("ok", false)))
        {
            if (auto* arr = r["tracks"].getArray())
                for (auto& t : *arr)
                    trackLines.add (t["name_ar"].toString());
        }
        else
            tracksStatus = r.getProperty ("reply_ar", juce::var (tr ("حصلت مشكلة والتوزيع ما اتبنيش، جرّب تاني أو افتح الشات", "Something went wrong and the arrangement was not built, try again or open the chat"))).toString();
        showScreen (8);
    });
}

void MixElDabbahEditor::paintScreens (juce::Graphics& g)
{
    hitRects.clear();
    hitActions.clear();
    const auto fg    = darkMode ? juce::Colours::white : juce::Colours::black;
    const auto grey  = juce::Colour (0xff808080);
    const auto cardBg    = juce::Colour (0xff141517);
    const auto cardEdge  = juce::Colour (0xff2c2e31);
    auto zone = [this] (juce::Rectangle<int> r, std::function<void()> fn) { hitRects.add (r); hitActions.add (std::move (fn)); };
    auto card = [&] (juce::Rectangle<int> r, bool on)
    {
        g.setColour (on ? juce::Colours::white : cardBg);
        g.fillRoundedRectangle (r.toFloat(), 14.0f);
        if (! on) { g.setColour (cardEdge); g.drawRoundedRectangle (r.toFloat().reduced (0.5f), 14.0f, 1.0f); }
    };
    auto arText = [&] (const juce::String& t, juce::Rectangle<int> r, float size, juce::Colour c, int maxLines = 2)
    { g.setColour (c); g.setFont (size); g.drawFittedText (t, r, juce::Justification::centredRight, maxLines); };
    auto backZone = [&] (int target)
    {
        auto r = juce::Rectangle<int> (24, 56, 90, 28);
        arText (tr ("رجوع ←", "← Back"), r, 14.0f, grey, 1);
        zone (r, [this, target] { showScreen (target); });
    };
    auto bigButton = [&] (const juce::String& t, juce::Rectangle<int> r, std::function<void()> fn)
    {
        g.setColour (juce::Colours::white);
        g.fillRoundedRectangle (r.toFloat(), r.getHeight() / 2.0f);
        g.setColour (juce::Colours::black);
        g.setFont (juce::jmin (17.0f, r.getHeight() * 0.4f));
        g.drawFittedText (t, r, juce::Justification::centred, 1);
        zone (r, std::move (fn));
    };
    auto area = getLocalBounds().withTrimmedTop (90).reduced (48, 24);
    // fonts scale with the hosted window size so cards stay readable at small DAW sizes
    const float fs = juce::jlimit (0.62f, 1.0f, juce::jmin (getWidth() / 960.0f, getHeight() / 920.0f) * 1.15f);

    if (screen == 1)   // ---------- choice: شات بوت | المطلوب ----------
    {
        arText (tr ("اختار اللي محتاجه", "Pick what you need"), area.removeFromTop ((int) (44 * fs + 10)), 26.0f * fs, fg, 1);
        auto row = area.withSizeKeepingCentre (juce::jmin (area.getWidth(), 720), juce::jmin (area.getHeight() - 20, (int) (260 * fs + 60)));
        auto right = row.removeFromRight (row.getWidth() / 2).reduced (10);
        auto left  = row.reduced (10);
        card (right, false);
        {
            auto rc = right.reduced (14);
            arText (tr ("شات بوت", "Chatbot"), rc.removeFromTop (rc.getHeight() / 2).reduced (2), 24.0f * fs, fg, 1);
            arText (tr ("كلميني وأنا أظبطك", "Talk to me and I will set you up"), rc.reduced (2), 15.0f * fs, grey, 2);
        }
        zone (right.expanded (10), [this] { showScreen (9); });
        card (left, false);
        {
            auto rc = left.reduced (14);
            arText (tr ("المطلوب", "The job"), rc.removeFromTop (rc.getHeight() / 2).reduced (2), 24.0f * fs, fg, 1);
            arText (tr ("ميكس · ماستر · توزيع · هندسة صوت", "Mix · Master · Arrange · Sound engineering"), rc.reduced (2), 15.0f * fs, grey, 2);
        }
        zone (left.expanded (10), [this] { showScreen (2); });
        return;
    }

    if (screen == 2)   // ---------- needs: 4 toggle cards + ابدأ ----------
    {
        arText (tr ("المطلوب", "The job"), area.removeFromTop ((int) (44 * fs + 10)), 26.0f * fs, fg, 1);
        static const char* namesAr[4] = { "ميكس", "ماستر", "توزيع", "هندسة صوت" };
        static const char* namesEn[4] = { "Mix", "Master", "Arrange", "Sound eng" };
        auto row = area.removeFromTop (juce::jmin (area.getHeight() - 90, (int) (180 * fs + 40)));
        const int cw = (row.getWidth() - 3 * 12) / 4;
        for (int i = 3; i >= 0; --i)   // RTL: ميكس rightmost
        {
            auto c = row.removeFromRight (cw).reduced (4);
            card (c, needSel[i]);
            arText (tr (namesAr[i], namesEn[i]), c.reduced (8), 18.0f * fs, needSel[i] ? juce::Colours::black : fg, 2);
            zone (c, [this, i] { needSel[i] = ! needSel[i]; repaint(); });
            row.removeFromRight (12);
        }
        bigButton (tr ("ابدأ", "Start"), area.withSizeKeepingCentre (juce::jmin (260, area.getWidth() - 40), juce::jmin (52, area.getHeight() - 20)).translated (0, 20),
                   [this] { computePlan(); showScreen (3); });
        backZone (1);
        return;
    }

    if (screen == 3)   // ---------- reference source ----------
    {
        arText (tr ("المرجع", "Reference"), area.removeFromTop ((int) (44 * fs + 10)), 26.0f * fs, fg, 1);
        static const char* namesAr[3] = { "من يوتيوب", "أغنية على الجهاز", "من غير مرجع" };
        static const char* namesEn[3] = { "From YouTube", "Song on device", "No reference" };
        auto row = area.removeFromTop (juce::jmin (area.getHeight() - 40, (int) (180 * fs + 40)));
        const int cw = (row.getWidth() - 2 * 12) / 3;
        for (int i = 0; i < 3; ++i)   // RTL: من يوتيوب rightmost
        {
            auto c = row.removeFromRight (cw).reduced (4);
            card (c, false);
            arText (tr (namesAr[i], namesEn[i]), c.reduced (8), 18.0f * fs, fg, 3);
            if (i == 0) zone (c, [this] { showScreen (4); });
            if (i == 1) zone (c, [this] { pickReferenceFile(); });
            if (i == 2) zone (c, [this] { showScreen (5); });
            row.removeFromRight (12);
        }
        backZone (2);
        return;
    }

    if (screen == 4)   // ---------- YouTube picker (search box = refIn/refBtn, placed by resized) ----------
    {
        arText (tr ("اختار من يوتيوب", "Pick from YouTube"), area.removeFromTop ((int) (40 * fs + 8)), 22.0f * fs, fg, 1);
        area.removeFromTop ((int) (70 * fs + 20));   // space for the search row (refIn/refBtn children)
        auto btnArea = area.removeFromBottom (juce::jmin (60, area.getHeight() / 4));
        auto grid = area;
        const int cols = 3, rows = 2;
        const int tw = (grid.getWidth() - (cols - 1) * 12) / cols;
        const int th = juce::jmax (40, (grid.getHeight() - (rows - 1) * 12) / rows);
        int idx = 0;
        if (auto* res = refResults.getArray())
            for (int rr = 0; rr < rows; ++rr)
                for (int cc = cols - 1; cc >= 0; --cc, ++idx)   // RTL grid
                {
                    if (idx >= res->size()) break;
                    auto t = juce::Rectangle<int> (grid.getX() + cc * (tw + 12), grid.getY() + rr * (th + 12), tw, th);
                    card (t, idx == ytSelected);
                    auto title = (*res)[idx]["title"].toString();
                    arText (title, t.reduced (8), 13.0f * fs, idx == ytSelected ? juce::Colours::black : fg, 3);
                    const int mine = idx;
                    zone (t, [this, mine] { ytSelected = mine; repaint(); });
                }
        if (! refResults.isArray())
            arText (tr ("ابحث فوق واختار نتيجة", "Search above and pick a result"), grid, 16.0f * fs, grey, 1);
        bigButton (tr ("تأكيد", "Confirm"), btnArea.withSizeKeepingCentre (juce::jmin (220, btnArea.getWidth() - 40), juce::jmin (48, btnArea.getHeight() - 8)),
                   [this] { showScreen (5); });
        backZone (3);
        return;
    }

    if (screen == 5)   // ---------- input source ----------
    {
        arText (tr ("مصدر الصوت", "Audio source"), area.removeFromTop ((int) (44 * fs + 10)), 26.0f * fs, fg, 1);
        auto row = area.withSizeKeepingCentre (juce::jmin (area.getWidth(), 720), juce::jmin (area.getHeight() - 20, (int) (240 * fs + 50)));
        auto right = row.removeFromRight (row.getWidth() / 2).reduced (10);
        auto left  = row.reduced (10);
        card (right, false);
        {
            auto rc = right.reduced (14);
            arText (tr ("من الـDAW", "From the DAW"), rc.removeFromTop (rc.getHeight() / 2).reduced (2), 22.0f * fs, fg, 1);
            arText (tr ("يسجّل من التراك المفتوح", "Records from the open track"), rc.reduced (2), 14.0f * fs, grey, 2);
        }
        zone (right.expanded (10), [this] { startRun(); });
        card (left, false);
        {
            auto rc = left.reduced (14);
            arText (tr ("عندي أغنية على الجهاز", "I have a song on my device"), rc.removeFromTop (rc.getHeight() / 2).reduced (2), 22.0f * fs, fg, 1);
            arText (tr ("ملف wav / mp3 من جهازك", "A wav / mp3 file from your device"), rc.reduced (2), 14.0f * fs, grey, 2);
        }
        zone (left.expanded (10), [this] { pickInputFile(); });
        backZone (3);
        return;
    }

    if (screen == 6)   // ---------- analysis + repair progress ----------
    {
        if (robotImage.isValid())
        {
            const int rh = juce::jmin ((int) (180 * fs + 40), getHeight() * 24 / 100);
            g.drawImage (robotImage, getLocalBounds().withSizeKeepingCentre (rh * robotImage.getWidth() / juce::jmax (1, robotImage.getHeight()), rh).withY (juce::jmin (100, getHeight() / 9)).toFloat());
        }
        arText (progressTitle.isNotEmpty() ? progressTitle : tr ("بيسمع صوتك…", "Listening to your voice..."),
                area.removeFromTop (juce::jmin ((int) (300 * fs), area.getHeight() * 40 / 100)).removeFromBottom ((int) (40 * fs + 8)), 24.0f * fs, fg, 1);
        arText (progressSub.isNotEmpty() ? progressSub : tr ("التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف",
                                                             "The analysis detects the maqam and key, then the repair runs until the voice is clean"),
                area.removeFromTop ((int) (26 * fs + 8)), 14.0f * fs, grey, 1);
        area.removeFromTop (8);
        int step = 1;
        const int stepH = juce::jmin ((int) (26 * fs + 8), juce::jmax (18, area.getHeight() / 12));
        arText (juce::String (step++) + tr (". قراءة الملف وتحديد النوع", ". Reading the file and detecting the type"), area.removeFromTop (stepH), 15.0f * fs, grey, 1);
        arText (juce::String (step++) + tr (". تحديد المقام والدرجة والسرعة", ". Detecting the maqam, key and tempo"), area.removeFromTop (stepH), 15.0f * fs, grey, 1);
        for (auto& pl : planLines)
            arText (juce::String (step++) + ". " + pl, area.removeFromTop (stepH), 15.0f * fs, grey, 1);
        auto r = juce::Rectangle<int> (24, getHeight() - 56, 120, 32);
        arText (tr ("إلغاء ✕", "Cancel ✕"), r, 15.0f * fs, grey, 1);
        zone (r, [this] { ++activeRunToken; showScreen (5); });
        return;
    }

    if (screen == 7)   // ---------- detected maqam confirm gate ----------
    {
        arText (tr ("لقيت المقام", "I found the maqam"), area.removeFromTop ((int) (60 * fs + 10)), 20.0f * fs, grey, 1);
        juce::String mqLine = detectedMaqam + (detectedRoot.isNotEmpty() ? tr (" على ", " on ") + detectedRoot : "");
        if (detectedBpm > 0.0) mqLine += "  (" + juce::String (juce::roundToInt (detectedBpm)) + " BPM)";
        arText (mqLine, area.removeFromTop ((int) (70 * fs + 16)), juce::jmin (36.0f * fs, area.getHeight() / 5.0f), fg, 1);
        const juce::String sub = maqamUncertain && maqamWarning.isNotEmpty()
            ? maqamWarning
            : tr ("راجع المقام والسرعة قبل ما أكمّل، لو مش مظبوط ارجع وغيّر المصدر",
                  "Check the maqam and tempo before I continue; if wrong go back and change the source");
        arText (sub, area.removeFromTop ((int) (40 * fs + 10)), 14.0f * fs, grey, 2);
        bigButton (maqamUncertain ? tr ("اختار في الشات", "Pick in chat") : tr ("تمام، كمّل", "OK, continue"),
                   area.withSizeKeepingCentre (juce::jmin (260, area.getWidth() - 40), 52).translated (0, 24),
                   [this] { runArrangement(); });
        backZone (5);
        return;
    }

    if (screen == 8)   // ---------- tracks + per-track يعدّل into the chat ----------
    {
        arText (tr ("التراكت · اضغط يعدّل عشان تتكلم على تراك", "Tracks · press Edit to talk about a track"), area.removeFromTop (44).removeFromTop (36), 16.0f, grey, 1);
        if (trackLines.isEmpty())
            arText (tracksStatus.isNotEmpty() ? tracksStatus : tr ("لسه مفيش تراكت جاهزة، التوزيع بيتبني بعد ما تكمّل التشغيل", "No tracks ready yet, the arrangement builds after you finish the run"),
                    area.removeFromTop (60), 15.0f, grey, 2);
        for (auto& t : trackLines)
        {
            auto rowR = area.removeFromTop (52).reduced (0, 4);
            card (rowR, false);
            auto chip = rowR.removeFromLeft (84).reduced (8, 6);
            g.setColour (juce::Colours::white);
            g.fillRoundedRectangle (chip.toFloat(), 8.0f);
            g.setColour (juce::Colours::black);
            g.setFont (13.0f);
            g.drawFittedText (tr ("يعدّل ✎", "Edit ✎"), chip, juce::Justification::centred, 1);
            arText (t, rowR.reduced (10, 0), 16.0f, fg, 1);
            const juce::String name = t;
            zone (chip, [this, name]
            {
                addChat ("BeatBot", tr ("فتحت تراك ", "Opened track ") + name + tr (". عايز تغيّر إيه فيه؟", ". What do you want to change in it?"));   // engine: track_revise.open_track (tested)
                showScreen (9);
            });
        }
        bigButton (tr ("افتح الشات", "Open the chat"), area.withSizeKeepingCentre (220, 48).translated (0, 20),
                   [this] { showScreen (9); });
        return;
    }
}

int MixElDabbahEditor::uiTestAllChildButtonsCount() const
{
    int n = 0;
    for (auto* c : getChildren())
        if (dynamic_cast<juce::Button*> (c) != nullptr) ++n;
    return n;
}

juce::String MixElDabbahEditor::uiTestClickChildButton (int idx)
{
    int cur = 0;
    for (auto* c : getChildren())
    {
        if (auto* b = dynamic_cast<juce::Button*> (c))
        {
            if (cur == idx)
            {
                const juce::String nm = b->getButtonText().isNotEmpty() ? b->getButtonText() : b->getName();
                b->triggerClick();
                return nm;
            }
            ++cur;
        }
    }
    return {};
}
