#!/usr/bin/env python3
# Stage 2: applyTheme covers every switchable control; paintScreens + progress texts via tr();
# adaptive settings layout that cannot overlap at small DAW window sizes.
from pathlib import Path

p = Path("juce-plugin/Source/PluginEditor.cpp")
s = p.read_text(encoding="utf-8")

def rep(old, new):
    global s
    assert old in s, "NOT FOUND: " + old[:80]
    assert s.count(old) == 1, "NOT UNIQUE: " + old[:80]
    s = s.replace(old, new, 1)

# ---------- A. applyTheme covers every switchable control ----------
rep('''    homeVersion.setText ("BeatBot v1.0", juce::dontSendNotification);
    const auto fg = darkMode ? juce::Colours::white : juce::Colours::black;''',
'''    homeVersion.setText ("BeatBot v1.0", juce::dontSendNotification);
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
        static const char* rhythmAr[4] = { "مقسوم Maqsum", "صعيدي Saidi", "بلدي Baladi", "واحدة Wahda" };
        static const char* rhythmEn[4] = { "Maqsum", "Saidi", "Baladi", "Wahda" };
        const int rsel = rhythmBox.getSelectedId();
        rhythmBox.clear (juce::dontSendNotification);
        for (int r2 = 0; r2 < 4; ++r2) rhythmBox.addItem (tr (rhythmAr[r2], rhythmEn[r2]), r2 + 1);
        rhythmBox.setSelectedId (rsel > 0 ? rsel : 1, juce::dontSendNotification);
        soundPill.setOptions (arabicUi ? juce::StringArray { "كتابة", "صوت + كتابة" }
                                       : juce::StringArray { "Typing", "Voice + typing" });
        sizePill.setOptions (arabicUi ? juce::StringArray { "كبير", "عادي", "صغير" }
                                      : juce::StringArray { "Large", "Normal", "Small" });
        chatIn.setTextToShowWhenEmpty (tr ("اكتب أو الصق هنا...", "Type or paste here..."), juce::Colours::grey);
        refIn.setTextToShowWhenEmpty (tr ("اسم أغنية أو لينك يوتيوب كمرجع...", "Song name or YouTube link as a reference..."), juce::Colours::grey);
        modeHint.setText (modeHint.getText(), juce::dontSendNotification);  // re-rendered by setMode; placeholder text follows via tr at set time
    }
    const auto fg = darkMode ? juce::Colours::white : juce::Colours::black;''')

# ---------- B. showRunResult / runMode ----------
rep('{ addChat ("خطأ", r.getProperty ("error", "no reply from the local engine").toString()); return; }\n    if (auto* steps = r["steps"].getArray())',
    '{ addChat (tr ("خطأ", "Error"), r.getProperty ("error", "no reply from the local engine").toString()); return; }\n    if (auto* steps = r["steps"].getArray())')
rep('addChat ("BeatBot", "ملف: " + p.value.toString());',
    'addChat ("BeatBot", tr ("ملف: ", "File: ") + p.value.toString());')
rep('{ addChat ("BeatBot", "اختار ملف الصوت الأول."); return; }',
    '{ addChat ("BeatBot", tr ("اختار ملف الصوت الأول.", "Pick the audio file first.")); return; }')
rep('addChat ("BeatBot", "شغّال... (ممكن ياخد وقت)");',
    'addChat ("BeatBot", tr ("شغّال... (ممكن ياخد وقت)", "Running... (can take a while)"));')
rep('{ addChat ("BeatBot", arabicUi ? "تعلّم من يوتيوب مقفول من الإعدادات" : "YouTube learning is off in Settings"); return; }',
    '{ addChat ("BeatBot", tr ("تعلّم من يوتيوب مقفول من الإعدادات", "YouTube learning is off in Settings")); return; }')

# ---------- C. computePlan ----------
rep('''    if (needSel[3]) planLines.add ("هندسة صوت: تنضيف + إصلاح كليبينج + تصحيح النغمات النشاز");
    if (needSel[2]) planLines.add ("توزيع: بناء التراكت على المقام");
    if (needSel[0]) planLines.add ("ميكس");
    if (needSel[1]) planLines.add ("ماستر");
    if (planLines.isEmpty()) planLines.add ("هسألك في الشات ونظبطها واحدة واحدة");''',
'''    if (needSel[3]) planLines.add (tr ("هندسة صوت: تنضيف + إصلاح كليبينج + تصحيح النغمات النشاز",
                                       "Sound engineering: cleanup + clipping repair + off-key note correction"));
    if (needSel[2]) planLines.add (tr ("توزيع: بناء التراكت على المقام", "Arrangement: building the tracks on the maqam"));
    if (needSel[0]) planLines.add (tr ("ميكس", "Mix"));
    if (needSel[1]) planLines.add (tr ("ماستر", "Master"));
    if (planLines.isEmpty()) planLines.add (tr ("هسألك في الشات ونظبطها واحدة واحدة",
                                                "I will ask you in the chat and we set it up step by step"));''')

# ---------- D. pickers ----------
rep('chooser = std::make_unique<juce::FileChooser> ("اختار الأغنية المرجعية", juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");',
    'chooser = std::make_unique<juce::FileChooser> (tr ("اختار الأغنية المرجعية", "Choose the reference song"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");')
rep('chooser = std::make_unique<juce::FileChooser> ("اختار الأغنية من الجهاز", juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");',
    'chooser = std::make_unique<juce::FileChooser> (tr ("اختار الأغنية من الجهاز", "Choose the song from your device"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");')

# ---------- E. startRun / runArrangement progress texts ----------
rep('''    progressTitle = "بيسمع صوتك…";
    progressSub = "التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف";''',
'''    progressTitle = tr ("بيسمع صوتك…", "Listening to your voice...");
    progressSub = tr ("التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف",
                      "The analysis detects the maqam and key, then the repair runs until the voice is clean");''')
rep('else { detectedMaqam = "مش متأكد"; detectedRoot = ""; }',
    'else { detectedMaqam = tr ("مش متأكد", "Not sure"); detectedRoot = ""; }')
rep('''    progressTitle = "بيبني التوزيع…";
    progressSub = "المحرك بيرتب المراحل وبيراجع شغله لحد ما التراكت تجهز";''',
'''    progressTitle = tr ("بيبني التوزيع…", "Building the arrangement...");
    progressSub = tr ("المحرك بيرتب المراحل وبيراجع شغله لحد ما التراكت تجهز",
                      "The engine orders the stages and reviews its work until the tracks are ready");''')
rep('tracksStatus = r.getProperty ("reply_ar", juce::var ("حصلت مشكلة والتوزيع ما اتبنيش — جرّب تاني أو افتح الشات")).toString();',
    'tracksStatus = r.getProperty ("reply_ar", juce::var (tr ("حصلت مشكلة والتوزيع ما اتبنيش، جرّب تاني أو افتح الشات", "Something went wrong and the arrangement was not built, try again or open the chat"))).toString();')

# ---------- F. paintScreens ----------
rep('arText ("رجوع ←", r, 14.0f, grey, 1);',
    'arText (tr ("رجوع ←", "← Back"), r, 14.0f, grey, 1);')
rep('arText ("اختار اللي محتاجه", area.removeFromTop (44), 26.0f, fg, 1);',
    'arText (tr ("اختار اللي محتاجه", "Pick what you need"), area.removeFromTop (44), 26.0f, fg, 1);')
rep('''        arText ("شات بوت", right.removeFromTop (120).reduced (16), 24.0f, fg, 1);
        arText ("كلميني وأنا أظبطك", right.reduced (16), 15.0f, grey, 2);''',
'''        arText (tr ("شات بوت", "Chatbot"), right.removeFromTop (120).reduced (16), 24.0f, fg, 1);
        arText (tr ("كلميني وأنا أظبطك", "Talk to me and I will set you up"), right.reduced (16), 15.0f, grey, 2);''')
rep('''        arText ("المطلوب", left.removeFromTop (120).reduced (16), 24.0f, fg, 1);
        arText ("ميكس · ماستر · توزيع · هندسة صوت", left.reduced (16), 15.0f, grey, 2);''',
'''        arText (tr ("المطلوب", "The job"), left.removeFromTop (120).reduced (16), 24.0f, fg, 1);
        arText (tr ("ميكس · ماستر · توزيع · هندسة صوت", "Mix · Master · Arrange · Sound engineering"), left.reduced (16), 15.0f, grey, 2);''')
rep('''        arText ("المطلوب", area.removeFromTop (44), 26.0f, fg, 1);
        static const char* names[4] = { "ميكس", "ماستر", "توزيع", "هندسة صوت" };''',
'''        arText (tr ("المطلوب", "The job"), area.removeFromTop (44), 26.0f, fg, 1);
        static const char* namesAr[4] = { "ميكس", "ماستر", "توزيع", "هندسة صوت" };
        static const char* namesEn[4] = { "Mix", "Master", "Arrange", "Sound eng" };''')
rep('arText (names[i], c.reduced (8), 18.0f, needSel[i] ? juce::Colours::black : fg, 1);',
    'arText (tr (namesAr[i], namesEn[i]), c.reduced (8), 18.0f, needSel[i] ? juce::Colours::black : fg, 1);')
rep('bigButton ("ابدأ", area.withSizeKeepingCentre (260, 52).translated (0, 30),',
    'bigButton (tr ("ابدأ", "Start"), area.withSizeKeepingCentre (260, 52).translated (0, 30),')
rep('''        arText ("المرجع", area.removeFromTop (44), 26.0f, fg, 1);
        static const char* names[3] = { "من يوتيوب", "أغنية على الجهاز", "من غير مرجع" };''',
'''        arText (tr ("المرجع", "Reference"), area.removeFromTop (44), 26.0f, fg, 1);
        static const char* namesAr[3] = { "من يوتيوب", "أغنية على الجهاز", "من غير مرجع" };
        static const char* namesEn[3] = { "From YouTube", "Song on device", "No reference" };''')
rep('arText (names[i], c.reduced (8), 18.0f, fg, 2);',
    'arText (tr (namesAr[i], namesEn[i]), c.reduced (8), 18.0f, fg, 2);')
rep('arText ("اختار من يوتيوب", area.removeFromTop (40), 22.0f, fg, 1);',
    'arText (tr ("اختار من يوتيوب", "Pick from YouTube"), area.removeFromTop (40), 22.0f, fg, 1);')
rep('arText ("ابحث فوق واختار نتيجة", grid, 16.0f, grey, 1);',
    'arText (tr ("ابحث فوق واختار نتيجة", "Search above and pick a result"), grid, 16.0f, grey, 1);')
rep('bigButton ("تأكيد", area.withSizeKeepingCentre (220, 48).translated (0, area.getHeight() - 60),',
    'bigButton (tr ("تأكيد", "Confirm"), area.withSizeKeepingCentre (220, 48).translated (0, area.getHeight() - 60),')
rep('arText ("مصدر الصوت", area.removeFromTop (44), 26.0f, fg, 1);',
    'arText (tr ("مصدر الصوت", "Audio source"), area.removeFromTop (44), 26.0f, fg, 1);')
rep('''        arText ("من الـDAW", right.removeFromTop (110).reduced (16), 22.0f, fg, 1);
        arText ("يسجّل من التراك المفتوح", right.reduced (16), 14.0f, grey, 2);''',
'''        arText (tr ("من الـDAW", "From the DAW"), right.removeFromTop (110).reduced (16), 22.0f, fg, 1);
        arText (tr ("يسجّل من التراك المفتوح", "Records from the open track"), right.reduced (16), 14.0f, grey, 2);''')
rep('''        arText ("عندي أغنية على الجهاز", left.removeFromTop (110).reduced (16), 22.0f, fg, 1);
        arText ("ملف wav / mp3 من جهازك", left.reduced (16), 14.0f, grey, 2);''',
'''        arText (tr ("عندي أغنية على الجهاز", "I have a song on my device"), left.removeFromTop (110).reduced (16), 22.0f, fg, 1);
        arText (tr ("ملف wav / mp3 من جهازك", "A wav / mp3 file from your device"), left.reduced (16), 14.0f, grey, 2);''')
rep('''        arText (progressTitle.isNotEmpty() ? progressTitle : "بيسمع صوتك…", area.removeFromTop (300).removeFromBottom (40), 24.0f, fg, 1);
        arText (progressSub.isNotEmpty() ? progressSub : "التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف", area.removeFromTop (26), 14.0f, grey, 1);
        int step = 1;
        arText (juce::String (step++) + ". قراءة الملف وتحديد النوع", area.removeFromTop (26), 15.0f, grey, 1);
        arText (juce::String (step++) + ". تحديد المقام والدرجة والسرعة", area.removeFromTop (26), 15.0f, grey, 1);''',
'''        arText (progressTitle.isNotEmpty() ? progressTitle : tr ("بيسمع صوتك…", "Listening to your voice..."),
                area.removeFromTop (juce::jmin (300, area.getHeight() * 45 / 100)).removeFromBottom (40), 24.0f, fg, 1);
        arText (progressSub.isNotEmpty() ? progressSub : tr ("التحليل بيحدد المقام والدرجة، وبعدها الإصلاح بيمشي لحد ما الصوت ينضف",
                                                             "The analysis detects the maqam and key, then the repair runs until the voice is clean"),
                area.removeFromTop (26), 14.0f, grey, 1);
        int step = 1;
        arText (juce::String (step++) + tr (". قراءة الملف وتحديد النوع", ". Reading the file and detecting the type"), area.removeFromTop (26), 15.0f, grey, 1);
        arText (juce::String (step++) + tr (". تحديد المقام والدرجة والسرعة", ". Detecting the maqam, key and tempo"), area.removeFromTop (26), 15.0f, grey, 1);''')
rep('''        if (robotImage.isValid())
        {
            const int rh = 180;
            g.drawImage (robotImage, getLocalBounds().withSizeKeepingCentre (rh * robotImage.getWidth() / juce::jmax (1, robotImage.getHeight()), rh).withY (110).toFloat());
        }''',
'''        if (robotImage.isValid())
        {
            const int rh = juce::jmin (180, getHeight() * 22 / 100);
            g.drawImage (robotImage, getLocalBounds().withSizeKeepingCentre (rh * robotImage.getWidth() / juce::jmax (1, robotImage.getHeight()), rh).withY (juce::jmin (110, getHeight() / 8)).toFloat());
        }''')
rep('arText ("إلغاء ✕", r, 14.0f, grey, 1);',
    'arText (tr ("إلغاء ✕", "Cancel ✕"), r, 14.0f, grey, 1);')
rep('''        arText ("لقيت المقام", area.removeFromTop (60), 20.0f, grey, 1);
        arText (detectedMaqam + (detectedRoot.isNotEmpty() ? " على " + detectedRoot : ""),
                area.removeFromTop (70), 40.0f, fg, 1);
        arText ("راجع المقام قبل ما أكمّل — لو مش مظبوط ارجع وغيّر المصدر", area.removeFromTop (30), 14.0f, grey, 1);''',
'''        arText (tr ("لقيت المقام", "I found the maqam"), area.removeFromTop (60), 20.0f, grey, 1);
        arText (detectedMaqam + (detectedRoot.isNotEmpty() ? tr (" على ", " on ") + detectedRoot : ""),
                area.removeFromTop (70), 40.0f, fg, 1);
        arText (tr ("راجع المقام قبل ما أكمّل، لو مش مظبوط ارجع وغيّر المصدر", "Check the maqam before I continue, if it is wrong go back and change the source"), area.removeFromTop (30), 14.0f, grey, 1);''')
rep('bigButton ("تمام، كمّل", area.withSizeKeepingCentre (260, 52).translated (0, 40),',
    'bigButton (tr ("تمام، كمّل", "OK, continue"), area.withSizeKeepingCentre (260, 52).translated (0, 40),')
rep('arText ("التراكت · اضغط يعدّل عشان تتكلم على تراك", area.removeFromTop (36), 16.0f, grey, 1);',
    'arText (tr ("التراكت · اضغط يعدّل عشان تتكلم على تراك", "Tracks · press Edit to talk about a track"), area.removeFromTop (44).removeFromTop (36), 16.0f, grey, 1);')
rep('arText (tracksStatus.isNotEmpty() ? tracksStatus : "لسه مفيش تراكت جاهزة — التوزيع بيتبني بعد ما تكمّل التشغيل",',
    'arText (tracksStatus.isNotEmpty() ? tracksStatus : tr ("لسه مفيش تراكت جاهزة، التوزيع بيتبني بعد ما تكمّل التشغيل", "No tracks ready yet, the arrangement builds after you finish the run"),')
rep('g.drawFittedText ("يعدّل ✎", chip, juce::Justification::centred, 1);',
    'g.drawFittedText (tr ("يعدّل ✎", "Edit ✎"), chip, juce::Justification::centred, 1);')
rep('addChat ("BeatBot", "فتحت تراك " + name + ". عايز تغيّر إيه فيه؟");',
    'addChat ("BeatBot", tr ("فتحت تراك ", "Opened track ") + name + tr (". عايز تغيّر إيه فيه؟", ". What do you want to change in it?"));')
rep('bigButton ("افتح الشات", area.withSizeKeepingCentre (220, 48).translated (0, 20),',
    'bigButton (tr ("افتح الشات", "Open the chat"), area.withSizeKeepingCentre (220, 48).translated (0, 20),')

# ---------- G. adaptive settings layout (no overlap at small DAW sizes) ----------
rep('''    if (settingsOpen)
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
    }''',
'''    if (settingsOpen)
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
            portraitComp.setBounds (inner.removeFromTop (ph + 6).withSizeKeepingCentre (pw, ph));
            creditLabel.setBounds (inner.removeFromTop (26));
            phoneLabel.setBounds (inner.removeFromTop (22));
        }
        return;
    }''')

p.write_text(s, encoding="utf-8")
print("stage 2 OK")
