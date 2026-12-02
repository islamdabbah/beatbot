#include "PluginEditor.h"
#include <BinaryData.h>

MixElDabbahEditor::MixElDabbahEditor (MixElDabbahProcessor& p) : AudioProcessorEditor (p), proc (p)
{
    setSize (960, 920);
    chatLog.setMultiLine (true); chatLog.setReadOnly (true); chatLog.setScrollbarsShown (true);
    chatLog.setColour (juce::TextEditor::backgroundColourId, juce::Colour (0xff1c1f25));
    chatIn.setMultiLine (false); chatIn.setTextToShowWhenEmpty ("اكتب أو الصق هنا...", juce::Colours::grey);
    chatIn.onReturnKey = [this]{ sendChat(); };
    sendBtn.onClick = [this]{ sendChat(); };
    analyzeBtn.onClick = [this]{
        chooser = std::make_unique<juce::FileChooser> ("اختار ملف صوت", juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
        chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                              [this] (const juce::FileChooser& fc) { if (fc.getResult().existsAsFile()) analyzeFile (fc.getResult()); });
    };
    addAndMakeVisible (chatLog); addAndMakeVisible (chatIn);
    addAndMakeVisible (sendBtn); addAndMakeVisible (analyzeBtn);
    static const char* roots[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
    static const char* rhythms[4] = {"Maqsum مقسوم","Saidi صعيدي","Baladi بلدي","Wahda واحدة"};
    int i=0;
    for (auto& m : maqamat()) maqamBox.addItem (juce::String(m.nameAr)+" - "+m.id, ++i);
    for (int r=0;r<12;r++) rootBox.addItem (roots[r], r+1);
    for (int r=0;r<4;r++) rhythmBox.addItem (rhythms[r], r+1);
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
    dragLabel.setText ("اسحب الميدي من هنا / drag MIDI out", juce::dontSendNotification);
    dragLabel.setJustificationType (juce::Justification::centred);
    addAndMakeVisible (dragLabel);
    analysisLabel.setJustificationType (juce::Justification::centred);
    addAndMakeVisible (analysisLabel);
    // ---- mode selector (dark + amber), content type, run ----
    static const char* modeNames[4] = { "توزيع فقط / Arrange", "ميكس وماستر / Mix+Master", "هندسة صوت / Sound Eng", "السلسلة كلها / Full" };
    for (int m = 0; m < 4; ++m)
    {
        modeBtn[m].setButtonText (modeNames[m]);
        modeBtn[m].setClickingTogglesState (true);
        modeBtn[m].setRadioGroupId (101);
        modeBtn[m].setColour (juce::TextButton::buttonColourId, juce::Colour (0xff1c1f25));
        modeBtn[m].setColour (juce::TextButton::buttonOnColourId, juce::Colour (0xffd4af37));
        modeBtn[m].setColour (juce::TextButton::textColourOffId, juce::Colour (0xffe8e6e1));
        modeBtn[m].setColour (juce::TextButton::textColourOnId, juce::Colour (0xff14161a));
        modeBtn[m].onClick = [this, m] { setMode (m); };
        addAndMakeVisible (modeBtn[m]);
    }
    contentBox.addItem ("موسيقى / Music", 1);   contentBox.addItem ("غناء / Vocal", 2);
    contentBox.addItem ("بودكاست / Podcast", 3); contentBox.addItem ("قرآن / Quran (تنظيف فقط)", 4);
    contentBox.setSelectedId (1);
    addAndMakeVisible (contentBox); addAndMakeVisible (pickAudioBtn); addAndMakeVisible (runBtn);
    addAndMakeVisible (modeHint);
    modeHint.setColour (juce::Label::textColourId, juce::Colour (0xffb9b5ad));
    modeHint.setJustificationType (juce::Justification::centredRight);
    chatIn.setJustification (juce::Justification::centredRight);
    chatLog.setJustification (juce::Justification::topRight);
    pickAudioBtn.onClick = [this] {
        chooser = std::make_unique<juce::FileChooser> ("اختار ملف صوت", juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");
        chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                              [this] (const juce::FileChooser& fc) {
                                  if (fc.getResult().existsAsFile())
                                  { selectedAudio = fc.getResult(); addChat ("BeatBot", "الملف: " + selectedAudio.getFileName()); }
                              });
    };
    runBtn.onClick = [this] { runMode(); };
    refIn.setTextToShowWhenEmpty ("اسم أغنية أو لينك يوتيوب كمرجع...", juce::Colours::grey);
    refIn.setJustification (juce::Justification::centredRight);
    refIn.onReturnKey = [this] { refSend (refIn.getText().trim(), ! refState.isObject() || refState["stage"].toString() == "none"); };
    listenBtn.onClick = [this] {
        if (! proc.isCapturing())
        { proc.startCapture(); listenBtn.setButtonText ("وقّف وحلّل / Stop and analyze"); addChat ("BeatBot", "بسمع التراك... شغّل الأغنية في الـDAW وبعدين داس وقّف."); return; }
        auto f = juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("beatbot_capture.wav");
        listenBtn.setButtonText ("استمع على التراك / Listen on track");
        if (proc.stopCaptureToFile (f)) analyzeFile (f);
        else addChat ("BeatBot", "مسمعتش صوت كفاية (أقل من ثانية). شغّل التراك في الـDAW وجرب تاني.");
    };
    addAndMakeVisible (listenBtn);
    refBtn.onClick = [this] { refIn.onReturnKey(); };
    yesBtn.onClick = [this] { refSend ("أيوه", false); };
    noBtn.onClick  = [this] { refSend ("لا", false); };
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
    langPill.setOptions ({ "EN", "عربي" });
    soundPill.setOptions ({ "كتابة", "صوت + كتابة" });
    sizePill.setOptions ({ "كبير", "عادي", "صغير" });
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
    homeLayer.onClick = [this] { showHome (false); };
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
    addChat ("BeatBot", greetingText() + "\n" + creditText());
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

void MixElDabbahEditor::setMode (int m)
{
    mode = m;
    flowState = juce::var();                 // a new mode starts a fresh chat flow
    currentProposal = juce::var();
    const bool audioMode = (m == 1 || m == 2);
    contentBox.setVisible (m == 2 || m == 0 || m == 3);
    pickAudioBtn.setVisible (audioMode);
    runBtn.setVisible (audioMode);
    static const char* hints[4] = {
        "ابعت فكرتك في الشات (المقام والنغمة)، هعملك 3 أشكال من غير مطرب، وتختار.",
        "اختار ملف الصوت وداس شغّل. بالبلجنز اللي عندك بس.",
        "اختار نوع المحتوى وملف الصوت وداس شغّل (تنظيف وضبط مستوى).",
        "ابعت فكرتك في الشات، تختار الشكل، وبعدها بيكمل ميكس وماستر لوحده." };
    modeHint.setText (hints[m], juce::dontSendNotification);
    addChat ("BeatBot", hints[m]);
    resized();
}

void MixElDabbahEditor::showRunResult (const juce::var& r)
{
    if (! static_cast<bool> (r.getProperty ("ok", false)))
    { addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }
    if (auto* steps = r["steps"].getArray())
        for (auto& s : *steps)
            addChat ("BeatBot", s["step"].toString() + ": " + s["status"].toString()
                                      + (s.hasProperty ("why") && s["why"].toString().isNotEmpty() ? " (" + s["why"].toString() + ")" : ""));
    if (auto* f = r["files"].getDynamicObject())
        for (auto& p : f->getProperties())
            addChat ("BeatBot", "ملف: " + p.value.toString());
}

void MixElDabbahEditor::runMode()
{
    if (! selectedAudio.existsAsFile())
    { addChat ("BeatBot", "اختار ملف الصوت الأول."); return; }
    static const char* modeIds[4] = { "arrange", "mix_master", "sound_eng", "full" };
    static const char* contentIds[4] = { "music", "vocal", "podcast", "quran" };
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "run");
    o->setProperty ("mode", modeIds[mode]);
    o->setProperty ("content", mode == 2 ? contentIds[juce::jlimit (0, 3, contentBox.getSelectedId() - 1)] : "music");
    o->setProperty ("audio", selectedAudio.getFullPathName());
    o->setProperty ("out", outputRoot().getChildFile (selectedAudio.getFileNameWithoutExtension() + "_" + modeIds[mode]).getFullPathName());
    addChat ("BeatBot", "شغّال... (ممكن ياخد وقت)");
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) { showRunResult (r); });
}

void MixElDabbahEditor::refSend (const juce::String& text, bool asQuery)
{
    if (text.isEmpty()) return;
    if (! proc.ytLearn)   // تعلّم من يوتيوب toggle gates the whole reference feature
    { addChat ("BeatBot", arabicUi ? "تعلّم من يوتيوب مقفول من الإعدادات" : "YouTube learning is off in Settings"); return; }
    addChat ("انت", text);
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "ref");
    if (asQuery) o->setProperty ("query", text); else o->setProperty ("text", text);
    if (refState.isObject()) o->setProperty ("state", refState);
    refIn.clear();
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) {
        if (! static_cast<bool> (r.getProperty ("ok", false)))
        { addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }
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
    if (action == "confirmed") { confirmedRef = r["reference"]; refLabel.setText ("المرجع: " + confirmedRef["title"].toString(), juce::dontSendNotification); }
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
                addChat ("BeatBot", "شكل " + op["n"].toString() + " (" + op["bpm"].toString() + " BPM): " + op["dir"].toString());
    if (action == "mix_master" && r.hasProperty ("manifest"))
    {
        auto man = r["manifest"];
        if (man.hasProperty ("mix")) addChat ("BeatBot", "الميكس: " + man["mix"].toString());
        if (auto* miss = man["missing"].getArray())
            for (auto& m : *miss) addChat ("BeatBot", "ناقص: " + m["role"].toString() + " - " + m["why"].toString());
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
    addChat ("انت", text);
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
            { addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }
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
        { addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }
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
    addChat ("BeatBot", "بحلل: " + f.getFileName() + " ... (ممكن ياخد وقت)");
    auto* o = new juce::DynamicObject();
    o->setProperty ("cmd", "listen");
    o->setProperty ("audio", f.getFullPathName());
    o->setProperty ("out", juce::File::getSpecialLocation (juce::File::tempDirectory).getChildFile ("mixeldabbah_listen").getFullPathName());
    proc.sidecar->send (juce::var (o), [this] (const juce::var& r) {
        if (! static_cast<bool> (r.getProperty ("ok", false)))
        { addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }
        proc.lastAnalysis = r["report"]["maqam"].toString() + " / " + r["report"]["root"].toString();
        addChat ("BeatBot", r["text_ar"].toString());
    });
}

void MixElDabbahEditor::timerCallback()
{
    if (proc.lastAnalysis.isNotEmpty())
        analysisLabel.setText ("المقام: " + proc.lastAnalysis, juce::dontSendNotification);
}

// Credit text is the user's own wording, verbatim. Do not edit without his say-so.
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
        else
            c->setVisible (! settingsOpen && ! homeOpen && c->getProperties().getWithDefault ("hiddenByMode", true));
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
    settingsTitle.setText (arabicUi ? "الإعدادات" : "Settings", juce::dontSendNotification);
    langTitle.setText (arabicUi ? "اللغة" : "Language", juce::dontSendNotification);
    langSub.setText (arabicUi ? "لغة الكلام والشات" : "Speech and chat language", juce::dontSendNotification);
    darkTitle.setText (arabicUi ? "الشكل الغامق" : "Dark mode", juce::dontSendNotification);
    darkSub.setText (arabicUi ? "أسود وأبيض مريح للعين" : "Easy-on-the-eye black and white", juce::dontSendNotification);
    soundTitle.setText (arabicUi ? "الصوت" : "Sound", juce::dontSendNotification);
    soundSub.setText (arabicUi ? "الشات صوتي ولا كتابة" : "Voice chat or typing", juce::dontSendNotification);
    ytTitle.setText (arabicUi ? "تعلّم من يوتيوب" : "Learn from YouTube", juce::dontSendNotification);
    ytSub.setText (arabicUi ? "بيشتغل على جهازك بس، من غير ما يبعت حاجة برّه" : "Runs on your device only, sends nothing out", juce::dontSendNotification);
    sizeTitle.setText (arabicUi ? "حجم نافذة البرنامج" : "Window size", juce::dontSendNotification);
    sizeSub.setText (arabicUi ? "تكبير واجهة البرنامج فى الـDAW" : "Scale the plugin UI in the DAW", juce::dontSendNotification);
    aboutTitle.setText (arabicUi ? "حول" : "About", juce::dontSendNotification);
    homeTitle.setText ("BEATBOT", juce::dontSendNotification);
    homeDesc.setText (arabicUi ? "مساعدك الصوتي في الاستوديو: يسمع صوتك، يوزّعلك المقام، يوزّعلك موسيقى،\nويمكس ويماستر بالبلجنز اللي عندك."
                               : "Your studio assistant: hears you, arranges your maqam,\nmixes and masters with your plugins.", juce::dontSendNotification);
    homeCredit.setText (arabicUi ? "تم تطويري من المهندس اسلام دباح" : "Developed by Eng. Islam Dabbah", juce::dontSendNotification);
    homePhone.setText ("01091103633", juce::dontSendNotification);
    homeVersion.setText ("BeatBot v1.0", juce::dontSendNotification);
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
    if (! comp.isVisible()) return;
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
        auto s = getLocalBounds().reduced (48);
        s.removeFromTop (56);                                   // header: BeatBot left, gear right
        settingsTitle.setBounds (s.removeFromTop (48));
        s.removeFromTop (12);
        // About box first (pinned to the bottom), cards share what remains
        auto aboutArea = s.removeFromBottom (304).reduced (0, 4);
        auto layoutRow = [] (juce::Rectangle<int>& card, juce::Component& ctl, int ctlW,
                             juce::Label& title, juce::Label& sub)
        {
            auto row = card.removeFromTop (64);
            auto inner = row.reduced (18, 8);
            ctl.setBounds (inner.removeFromLeft (ctlW).withSizeKeepingCentre (ctlW, 36));
            title.setBounds (inner.removeFromTop (28));
            sub.setBounds (inner);
        };
        cardBounds[0] = s.removeFromTop (144); s.removeFromTop (12);
        {
            auto c0 = cardBounds[0];
            layoutRow (c0, langPill, 150, langTitle, langSub);
            layoutRow (c0, darkSwitch, 64, darkTitle, darkSub);
        }
        cardBounds[1] = s.removeFromTop (144); s.removeFromTop (12);
        {
            auto c1 = cardBounds[1];
            layoutRow (c1, soundPill, 190, soundTitle, soundSub);
            layoutRow (c1, ytSwitch, 64, ytTitle, ytSub);
        }
        cardBounds[2] = s.removeFromTop (80);
        {
            auto c2 = cardBounds[2];
            layoutRow (c2, sizePill, 230, sizeTitle, sizeSub);
        }
        aboutBoxBounds = aboutArea;
        {
            auto inner = aboutArea.reduced (14);
            aboutTitle.setBounds (inner.removeFromTop (24));
            const int pw = juce::jmin (inner.getWidth(), 130);
            const int ph = juce::jmin (pw * portraitImage.getHeight() / juce::jmax (1, portraitImage.getWidth()),
                                       inner.getHeight() - 84);
            portraitComp.setBounds (inner.removeFromTop (ph + 8).withSizeKeepingCentre (pw, ph));
            creditLabel.setBounds (inner.removeFromTop (28));
            phoneLabel.setBounds (inner.removeFromTop (24));
        }
        return;
    }
    auto r = getLocalBounds().reduced (20);
    r.removeFromTop (50);
    {
        auto row = r.removeFromTop (40);
        const int w = row.getWidth() / 4;
        for (int m = 0; m < 4; ++m) modeBtn[m].setBounds (row.removeFromLeft (w).reduced (3));
    }
    {
        auto row = r.removeFromTop (36);
        contentBox.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        pickAudioBtn.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        listenBtn.setBounds (row.removeFromLeft (230));
        row.removeFromLeft (8);
        runBtn.setBounds (row.removeFromLeft (140));
    }
    modeHint.setBounds (r.removeFromTop (28));
    {
        auto row = r.removeFromTop (36);
        refBtn.setBounds (row.removeFromRight (190));
        row.removeFromRight (6);
        noBtn.setBounds (row.removeFromRight (70)); row.removeFromRight (6);
        yesBtn.setBounds (row.removeFromRight (70)); row.removeFromRight (6);
        openYtBtn.setBounds (row.removeFromLeft (150)); row.removeFromLeft (6);
        refIn.setBounds (row);
        refLabel.setBounds (r.removeFromTop (24));
       #if JUCE_WEB_BROWSER
        if (ytPanel != nullptr) ytPanel->setBounds (r.removeFromTop (150));
       #endif
    }
    r.removeFromTop (8);
    maqamBox.setBounds (r.removeFromTop (36).removeFromLeft (220));
    r.removeFromTop (8);
    rootBox.setBounds (r.removeFromTop (36).removeFromLeft (220));
    r.removeFromTop (8);
    rhythmBox.setBounds (r.removeFromTop (36).removeFromLeft (220));
    r.removeFromTop (12);
    generateBtn.setBounds (r.removeFromTop (44).removeFromLeft (220));
    r.removeFromTop (12);
    dragLabel.setBounds (r.removeFromTop (60));
    analysisLabel.setBounds (r.removeFromTop (40));
    r.removeFromTop (8);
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
