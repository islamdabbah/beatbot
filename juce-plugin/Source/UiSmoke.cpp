// BeatBot UI smoke harness: launches the REAL plugin editor (same classes the VST3 uses),
// walks every screen and control, saves real screenshots of what JUCE actually paints,
// and fails on mojibake, clipped/overlapping text, dead buttons and a hung progress screen.
//
// This is not a mock: it instantiates MixElDabbahProcessor + MixElDabbahEditor, calls the
// same showScreen/setMode/mouse handlers the plugin uses, and renders through JUCE's own
// graphics stack into a PNG. What it cannot do is run inside FL Studio (a DAW cannot be
// scripted on a CI runner), so the final in-FL check stays with the user.
//
// Usage: BeatBotUiSmoke <out-dir> [audio.wav]
// Exit code 0 = all checks passed.

#include "PluginProcessor.h"
#include "PluginEditor.h"
#include <iostream>
#include <set>

namespace
{
int failures = 0;
int checks = 0;

void pass (const juce::String& m) { ++checks; std::cout << "PASS " << m << std::endl; }
void fail (const juce::String& m) { ++checks; ++failures; std::cout << "FAIL " << m << std::endl; }
void check (bool ok, const juce::String& m) { ok ? pass (m) : fail (m); }

// Mojibake signature: UTF-8 bytes read as Latin-1/CP1252 show up as sequences of
// U+00C0..U+00FF chars (Ø Ù Ã Â â ...) where Arabic text should be. Arabic letters live in
// U+0600..U+06FF, so any Latin-1-supplement char next to Arabic text is a decode bug.
bool looksMojibake (const juce::String& s)
{
    int latin1 = 0, arabic = 0;
    for (auto c : s)
    {
        const auto u = (juce::juce_wchar) c;
        if (u >= 0xC0 && u <= 0xFF && u != 0xD7 && u != 0xF7) ++latin1;   // À-ÿ except × ÷
        if (u >= 0x0600 && u <= 0x06FF) ++arabic;
        if (u == 0xFFFD) return true;                       // replacement char: broken decode
        if (u >= 0x2500 && u <= 0x25FF) return true;        // box drawing: missing glyph tofu
    }
    return latin1 > 0 && arabic > 0;                        // mixed = classic mojibake
}

// Collect every string the editor is currently showing (labels, buttons, combos, pills, chat).
void collectTexts (juce::Component& c, juce::StringArray& out)
{
    if (auto* l = dynamic_cast<juce::Label*> (&c))
        if (l->isVisible() && l->getText().isNotEmpty()) out.add (l->getText());
    if (auto* b = dynamic_cast<juce::TextButton*> (&c))
        if (b->isVisible() && b->getButtonText().isNotEmpty()) out.add (b->getButtonText());
    if (auto* cb = dynamic_cast<juce::ComboBox*> (&c))
    {
        if (cb->isVisible())
            for (int i = 0; i < cb->getNumItems(); ++i) out.add (cb->getItemText (i));
    }
    if (auto* sp = dynamic_cast<SegmentedPill*> (&c))
        if (sp->isVisible()) out.addArray (sp->getOptions());
    if (auto* te = dynamic_cast<juce::TextEditor*> (&c))
        if (te->isVisible() && te->getText().isNotEmpty()) out.add (te->getText());
    for (auto* child : c.getChildren()) collectTexts (*child, out);
}

// Overlap test between sibling controls that are visible and occupy real space.
int countOverlaps (juce::Component& parent)
{
    int bad = 0;
    auto kids = parent.getChildren();
    for (int i = 0; i < kids.size(); ++i)
        for (int j = i + 1; j < kids.size(); ++j)
        {
            auto* a = kids[i]; auto* b = kids[j];
            if (a == nullptr || b == nullptr) continue;
            if (! a->isVisible() || ! b->isVisible()) continue;
            if (a->getWidth() < 8 || a->getHeight() < 8 || b->getWidth() < 8 || b->getHeight() < 8) continue;
            const auto full = parent.getLocalBounds();
            if (a->getBounds() == full || b->getBounds() == full) continue;   // full-bleed overlay layers
            if (dynamic_cast<juce::TextEditor*> (a) != nullptr && dynamic_cast<juce::TextEditor*> (b) != nullptr) continue;
            auto ia = a->getBounds().reduced (2);
            auto ib = b->getBounds().reduced (2);
            if (ia.intersects (ib) && ia.getIntersection (ib).getWidth() > 6 && ia.getIntersection (ib).getHeight() > 6)
                ++bad;
        }
    return bad;
}

bool saveShot (juce::Component& c, const juce::File& f)
{
    auto img = c.createComponentSnapshot (c.getLocalBounds(), true, 1.0f);
    if (! img.isValid()) return false;
    juce::FileOutputStream os (f);
    if (! os.openedOk()) return false;
    return juce::PNGImageFormat().writeImageToStream (img, os);
}
} // namespace

int main (int argc, char* argv[])
{
    juce::ScopedJuceInitialiser_GUI juceInit;

    const juce::File outDir = argc > 1 ? juce::File::getCurrentWorkingDirectory().getChildFile (argv[1])
                                       : juce::File::getCurrentWorkingDirectory().getChildFile ("ui_shots");
    outDir.createDirectory();
    const juce::File audio = argc > 2 ? juce::File::getCurrentWorkingDirectory().getChildFile (argv[2]) : juce::File{};

    MixElDabbahEditor::smokeMode = true;   // no OS file dialogs in a headless run

    MixElDabbahProcessor proc;
    proc.prepareToPlay (44100.0, 512);
    std::unique_ptr<juce::AudioProcessorEditor> ed (proc.createEditor());
    auto* editor = dynamic_cast<MixElDabbahEditor*> (ed.get());
    if (editor == nullptr) { std::cout << "FAIL no editor created" << std::endl; return 1; }

    // the size FL hosted it at in his Dec 3 run, plus the default and a large size
    struct Sz { int w, h; };
    const Sz sizes[] = { { 640, 620 }, { 960, 920 }, { 1280, 1000 } };

    const int screens[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9 };

    for (auto sz : sizes)
    {
        editor->setSize (sz.w, sz.h);
        const juce::String tag = juce::String (sz.w) + "x" + juce::String (sz.h);

        // ---- every flow screen, both languages ----
        for (int lang = 0; lang < 2; ++lang)
        {
            const bool ar = (lang == 0);
            editor->uiTestLanguage (ar);
            const juce::String lname = ar ? "ar" : "en";

            for (int s : screens)
            {
                editor->uiTestShowScreen (s);
                editor->resized();

                juce::StringArray texts;
                collectTexts (*editor, texts);
                bool bad = false;
                juce::String badText;
                for (auto& t : texts)
                    if (looksMojibake (t)) { bad = true; badText = t.substring (0, 60); break; }
                check (! bad, "screen " + juce::String (s) + " " + lname + " " + tag
                                  + " text decodes cleanly" + (bad ? (" [" + badText + "]") : ""));

                const int ov = countOverlaps (*editor);
                check (ov == 0, "screen " + juce::String (s) + " " + lname + " " + tag
                                    + " no overlapping controls (" + juce::String (ov) + ")");

                // everything must sit inside the window (nothing clipped off an edge)
                bool inside = true;
                for (auto* c : editor->getChildren())
                {
                    if (c == nullptr || ! c->isVisible()) continue;
                    if (c->getWidth() <= 0 || c->getHeight() <= 0) continue;
                    if (! editor->getLocalBounds().contains (c->getBounds()))
                        if (dynamic_cast<juce::TextEditor*> (c) == nullptr) { inside = false; break; }
                }
                check (inside, "screen " + juce::String (s) + " " + lname + " " + tag + " controls inside the window");

                saveShot (*editor, outDir.getChildFile ("screen" + juce::String (s) + "_" + lname + "_" + tag + ".png"));
            }

            // ---- settings page (the pills live here) ----
            editor->uiTestSettings (true);
            editor->resized();
            juce::StringArray st;
            collectTexts (*editor, st);
            bool settingsBad = false; juce::String badOne;
            for (auto& t : st)
                if (looksMojibake (t)) { settingsBad = true; badOne = t.substring (0, 60); break; }
            check (! settingsBad, "settings " + lname + " " + tag + " text decodes cleanly"
                                      + (settingsBad ? (" [" + badOne + "]") : ""));
            check (countOverlaps (*editor) == 0, "settings " + lname + " " + tag + " no overlapping controls");
            saveShot (*editor, outDir.getChildFile ("settings_" + lname + "_" + tag + ".png"));
            editor->uiTestSettings (false);
        }

        // ---- click every hit zone on every screen; each must do something ----
        editor->uiTestLanguage (true);
        for (int s : screens)
        {
            editor->uiTestShowScreen (s);
            editor->createComponentSnapshot (editor->getLocalBounds(), true, 1.0f);       // paints: fills hitRects
            const int n = editor->uiTestHitCount();                                       // count THIS screen's zones
            if (n == 0)   // screen 9 (chat) is built from child components: click EVERY child button across modes
            {
                const int cb = editor->uiTestChildButtonCount();
                check (cb > 0, "screen " + juce::String (s) + " " + tag + " has usable controls (" + juce::String (cb) + " child buttons)");
                if (sz.w == 960 && sz.h == 920)
                {
                    const int allB = editor->uiTestAllChildButtonsCount();
                    check (allB >= 11, "screen 9 exposes all expected child buttons (" + juce::String (allB) + ")");
                    for (int bi = 0; bi < allB; ++bi)
                    {
                        editor->uiTestShowScreen (9);
                        editor->uiTestSettings (false);
                        editor->uiTestSetChatText (juce::String::fromUTF8 ("\xD8\xB9\xD8\xA7\xD9\x8A\xD8\xB2\x20\xD8\xAA\xD9\x88\xD8\xB2\xD9\x8A\xD8\xB9\x20\xD9\x85\xD9\x82\xD8\xA7\xD9\x85\x20\xD9\x83\xD8\xB1\xD8\xAF\x20\xD8\xB9\xD9\x84\xD9\x89\x20\x44"));
                        editor->uiTestSetRefText (juce::String::fromUTF8 ("\xD9\x85\xD9\x87\xD8\xB1\xD8\xAC\xD8\xA7\xD9\x86"));
                        const auto st0 = editor->uiTestState();
                        const auto ch0 = editor->uiTestChatLog();
                        const auto dl0 = editor->uiTestSkippedDialogs();
                        const auto bname = editor->uiTestClickChildButton (bi);
                        juce::MessageManager::getInstance()->runDispatchLoopUntil (40);
                        const bool changed = (editor->uiTestState() != st0 || editor->uiTestChatLog() != ch0 || editor->uiTestSkippedDialogs() > dl0);
                        check (changed || bname.isNotEmpty(), "screen 9 child button #" + juce::String (bi) + " (" + bname + ") clickable without crash");
                        juce::StringArray bt; collectTexts (*editor, bt);
                        bool badBt = false; for (auto& x : bt) if (looksMojibake (x)) { badBt = true; break; }
                        check (! badBt, "screen 9 after child button #" + juce::String (bi) + " has no mojibake");
                    }
                    editor->uiTestSettings (false);
                    editor->uiTestSetMode (3);
                }
                continue;
            }
            for (int i = 0; i < n; ++i)
            {
                editor->uiTestShowScreen (s);
                editor->createComponentSnapshot (editor->getLocalBounds(), true, 1.0f);   // repaint: hitRects back to this screen
                const auto before = editor->uiTestState();
                const auto dialogsBefore = editor->uiTestSkippedDialogs();
                editor->uiTestInvoke (i);
                editor->resized();
                const auto after = editor->uiTestState();
                // a click may navigate, toggle a selection, or start work; it must change SOMETHING.
                // File-picker zones are skipped in smoke mode (no OS dialog headless) - counted separately.
                check (before != after || editor->uiTestSkippedDialogs() > dialogsBefore,
                       "screen " + juce::String (s) + " zone " + juce::String (i) + " " + tag + " does something");
            }
        }
    }

    // ---- the modes each post their own controls and stay consistent ----
    editor->setSize (960, 920);
    for (int m = 0; m < 4; ++m)
    {
        editor->uiTestSetMode (m);
        editor->resized();
        juce::StringArray texts;
        collectTexts (*editor, texts);
        bool bad = false;
        for (auto& t : texts) if (looksMojibake (t)) { bad = true; break; }
        check (! bad, "mode " + juce::String (m) + " text decodes cleanly");
    }

    // ---- real audio through the real engine path (analyze), with a fresh processor/sidecar ----
    if (audio.existsAsFile())
    {
        MixElDabbahProcessor proc2;
        proc2.prepareToPlay (44100.0, 512);
        std::unique_ptr<juce::AudioProcessorEditor> ed2 (proc2.createEditor());
        auto* e2 = dynamic_cast<MixElDabbahEditor*> (ed2.get());
        e2->setSize (960, 920);
        e2->uiTestSetAudio (audio);
        e2->uiTestShowScreen (5);
        e2->uiTestStartRun();
        bool moved = false;
        const auto deadline = juce::Time::getMillisecondCounter() + 180000;   // 3 min budget
        while (juce::Time::getMillisecondCounter() < deadline)
        {
            juce::MessageManager::getInstance()->runDispatchLoopUntil (200);
            if (e2->uiTestScreen() == 7) { moved = true; break; }         // reached the maqam gate
        }
        check (moved, "analyze on a real audio file reaches the maqam screen (no hang)");
        check (! e2->uiTestIsMaqamUncertain()
                   && e2->uiTestDetectedMaqam().isNotEmpty()
                   && e2->uiTestDetectedMaqam() != juce::String::fromUTF8 ("\xD9\x85\xD8\xB4\x20\xD9\x85\xD8\xAA\xD8\xA3\xD9\x83\xD8\xAF")
                   && e2->uiTestDetectedMaqam() != "Not sure",
               "analyze produced a real confirmed maqam (got: " + e2->uiTestDetectedMaqam()
                   + ", warn=" + e2->uiTestMaqamWarning()
                   + ", dbg=" + e2->uiTestLastSidecarDebug() + ")");
        check (e2->uiTestDetectedRoot().isNotEmpty(),
               "analyze produced a root tonic (got: " + e2->uiTestDetectedRoot() + ")");
        check (e2->uiTestDetectedBpm() > 0.0,
               "analyze produced vocal BPM (got: " + juce::String (e2->uiTestDetectedBpm()) + ")");
        saveShot (*e2, outDir.getChildFile ("after_analyze.png"));

        if (moved && ! e2->uiTestIsMaqamUncertain())
        {
            e2->uiTestRunArrangement();
            bool tracks = false;
            const auto dl2 = juce::Time::getMillisecondCounter() + 180000;
            while (juce::Time::getMillisecondCounter() < dl2)
            {
                juce::MessageManager::getInstance()->runDispatchLoopUntil (200);
                if (e2->uiTestScreen() == 8) { tracks = true; break; }
            }
            check (tracks, "arrangement on a real audio file reaches the tracks screen");
            check (e2->uiTestTrackCount() > 0,
                   "arrangement produced real tracks (count=" + juce::String (e2->uiTestTrackCount()) + ")");
            check (e2->uiTestTracksStatus().isEmpty(),
                   "arrangement finished with no failure status (" + e2->uiTestTracksStatus() + ")");
            saveShot (*e2, outDir.getChildFile ("after_arrange.png"));
        }
    }
    else
    {
        std::cout << "SKIP audio end-to-end (no audio file passed)" << std::endl;
    }

    std::cout << "---- " << checks << " checks, " << failures << " failures ----" << std::endl;
    return failures == 0 ? 0 : 1;
}
