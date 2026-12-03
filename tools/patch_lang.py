#!/usr/bin/env python3
# One-shot patch: full arabicUi language switching + tr() helper in PluginEditor.cpp
from pathlib import Path

p = Path("juce-plugin/Source/PluginEditor.cpp")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    assert old in s, "NOT FOUND: " + old[:80]
    s = s.replace(old, new, count)

# --- tr() implementation right after the constructor's opening ---
rep("MixElDabbahEditor::MixElDabbahEditor (MixElDabbahProcessor& p) : AudioProcessorEditor (p), proc (p)\n{",
"""juce::String MixElDabbahEditor::tr (const char* ar, const char* en) const
{
    return arabicUi ? juce::String (juce::CharPointer_UTF8 (ar))
                    : juce::String (juce::CharPointer_UTF8 (en));
}

MixElDabbahEditor::MixElDabbahEditor (MixElDabbahProcessor& p) : AudioProcessorEditor (p), proc (p)
{""")

# --- constructor literals -> tr() ---
rep('chatIn.setTextToShowWhenEmpty ("اكتب أو الصق هنا...", juce::Colours::grey);',
    'chatIn.setTextToShowWhenEmpty (tr ("اكتب أو الصق هنا...", "Type or paste here..."), juce::Colours::grey);')

rep('chooser = std::make_unique<juce::FileChooser> ("اختار ملف صوت", juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");',
    'chooser = std::make_unique<juce::FileChooser> (tr ("اختار ملف صوت", "Choose an audio file"), juce::File{}, "*.wav;*.mp3;*.flac;*.m4a");')

rep('static const char* roots[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};\n    static const char* rhythms[4] = {"Maqsum مقسوم","Saidi صعيدي","Baladi بلدي","Wahda واحدة"};',
    'static const char* roots[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};')

rep('for (int r=0;r<4;r++) rhythmBox.addItem (rhythms[r], r+1);',
    '''static const char* rhythmsAr[4] = {"مقسوم Maqsum","صعيدي Saidi","بلدي Baladi","واحدة Wahda"};
    static const char* rhythmsEn[4] = {"Maqsum","Saidi","Baladi","Wahda"};
    for (int r=0;r<4;r++) rhythmBox.addItem (tr (rhythmsAr[r], rhythmsEn[r]), r+1);''')

rep('dragLabel.setText ("اسحب الميدي من هنا / drag MIDI out", juce::dontSendNotification);',
    'dragLabel.setText (tr ("اسحب الميدي من هنا", "drag MIDI out"), juce::dontSendNotification);')

rep('''    static const char* modeNames[4] = { "توزيع فقط / Arrange", "ميكس وماستر / Mix+Master", "هندسة صوت / Sound Eng", "السلسلة كلها / Full" };
    for (int m = 0; m < 4; ++m)
    {
        modeBtn[m].setButtonText (modeNames[m]);''',
'''    static const char* modeNamesAr[4] = { "توزيع فقط", "ميكس وماستر", "هندسة صوت", "السلسلة كلها" };
    static const char* modeNamesEn[4] = { "Arrange", "Mix+Master", "Sound Eng", "Full chain" };
    for (int m = 0; m < 4; ++m)
    {
        modeBtn[m].setButtonText (tr (modeNamesAr[m], modeNamesEn[m]));''')

rep('''    contentBox.addItem ("موسيقى / Music", 1);   contentBox.addItem ("غناء / Vocal", 2);
    contentBox.addItem ("بودكاست / Podcast", 3); contentBox.addItem ("قرآن / Quran (تنظيف فقط)", 4);
    contentBox.setSelectedId (1);''',
'''    {   // content types follow the selected language like every other control
        static const char* contentAr[4] = { "موسيقى", "غناء", "بودكاست", "قرآن (تنظيف فقط)" };
        static const char* contentEn[4] = { "Music", "Vocal", "Podcast", "Quran (cleanup only)" };
        for (int c = 0; c < 4; ++c) contentBox.addItem (tr (contentAr[c], contentEn[c]), c + 1);
        contentBox.setSelectedId (1);
    }''')

rep('{ selectedAudio = fc.getResult(); addChat ("BeatBot", "الملف: " + selectedAudio.getFileName()); }',
    '{ selectedAudio = fc.getResult(); addChat ("BeatBot", tr ("الملف: ", "File: ") + selectedAudio.getFileName()); }')

rep('refIn.setTextToShowWhenEmpty ("اسم أغنية أو لينك يوتيوب كمرجع...", juce::Colours::grey);',
    'refIn.setTextToShowWhenEmpty (tr ("اسم أغنية أو لينك يوتيوب كمرجع...", "Song name or YouTube link as a reference..."), juce::Colours::grey);')

rep('{ proc.startCapture(); listenBtn.setButtonText ("وقّف وحلّل / Stop and analyze"); addChat ("BeatBot", "بسمع التراك... شغّل الأغنية في الـDAW وبعدين داس وقّف."); return; }',
    '{ proc.startCapture(); listenBtn.setButtonText (tr ("وقّف وحلّل", "Stop and analyze")); addChat ("BeatBot", tr ("بسمع التراك... شغّل الأغنية في الـDAW وبعدين داس وقّف.", "Listening to the track... play the song in the DAW, then press Stop.")); return; }')

rep('listenBtn.setButtonText ("استمع على التراك / Listen on track");',
    'listenBtn.setButtonText (tr ("استمع على التراك", "Listen on track"));')

rep('else addChat ("BeatBot", "مسمعتش صوت كفاية (أقل من ثانية). شغّل التراك في الـDAW وجرب تاني.");',
    'else addChat ("BeatBot", tr ("مسمعتش صوت كفاية (أقل من ثانية). شغّل التراك في الـDAW وجرب تاني.", "Not enough audio heard (under a second). Play the track in the DAW and try again."));')

# --- setMode hints ---
rep('''    static const char* hints[4] = {
        "ابعت فكرتك في الشات (المقام والنغمة)، هعملك 3 أشكال من غير مطرب، وتختار.",
        "اختار ملف الصوت وداس شغّل. بالبلجنز اللي عندك بس.",
        "اختار نوع المحتوى وملف الصوت وداس شغّل (تنظيف وضبط مستوى).",
        "ابعت فكرتك في الشات، تختار الشكل، وبعدها بيكمل ميكس وماستر لوحده." };''',
'''    const juce::String hints[4] = {
        tr ("ابعت فكرتك في الشات (المقام والنغمة)، هعملك 3 أشكال من غير مطرب، وتختار.",
            "Send your idea in the chat (maqam and key), I will make 3 drafts without a singer, and you pick."),
        tr ("اختار ملف الصوت وداس شغّل. بالبلجنز اللي عندك بس.",
            "Pick the audio file and press Run. Your installed plugins only."),
        tr ("اختار نوع المحتوى وملف الصوت وداس شغّل (تنظيف وضبط مستوى).",
            "Pick the content type and audio file, then press Run (cleanup and level matching)."),
        tr ("ابعت فكرتك في الشات، تختار الشكل، وبعدها بيكمل ميكس وماستر لوحده.",
            "Send your idea in the chat, pick the draft, then it continues with mix and master on its own.") };''')

# --- greeting ---
rep('    addChat ("BeatBot", greetingText() + "\\n" + creditText());',
'''    addChat ("BeatBot", tr ("ازيك يا إسلام، عامل إيه النهارده؟ أنا BeatBot، قولي إيه اللي في دماغك ونبدأ.",
                            "Hey Islam, how are you today? I am BeatBot, tell me what is on your mind and let's start.")
                        + "\\n" + creditText());''')

# --- انت ---
rep('addChat ("انت", text);', 'addChat (tr ("انت", "You"), text);', count=2)

p.write_text(s, encoding="utf-8")
print("stage 1 OK")
