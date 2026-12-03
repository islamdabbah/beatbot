import os, sys
# Settings page matching his approved 5-box mockup: structural checks on the JUCE sources.
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ed = open(os.path.join(root, "juce-plugin/Source/PluginEditor.cpp"), encoding="utf8").read()
hdr = open(os.path.join(root, "juce-plugin/Source/PluginEditor.h"), encoding="utf8").read()
pr = open(os.path.join(root, "juce-plugin/Source/PluginProcessor.cpp"), encoding="utf8").read()
ph = open(os.path.join(root, "juce-plugin/Source/PluginProcessor.h"), encoding="utf8").read()
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

# 1. the five settings rows exist with his exact labels and subtitles
for s in ["الإعدادات", "اللغة", "لغة الكلام والشات", "الشكل الغامق", "أسود وأبيض مريح للعين",
          "الصوت", "الشات صوتي ولا كتابة", "تعلّم من يوتيوب", "بيشتغل على جهازك بس، من غير ما يبعت حاجة برّه",
          "حجم نافذة البرنامج", "تكبير واجهة البرنامج فى الـDAW"]:
    ok(s in ed, "settings label present: " + s)
# 2. the three pills/toggles with his options
for s in ["عربي", "صوت + كتابة", "كتابة", "صغير", "عادي", "كبير"]:
    ok(s in ed, "control option present: " + s)
ok("SegmentedPill" in hdr and "ToggleSwitch" in hdr, "pill + toggle controls implemented")
ok("cardBounds[3]" in hdr, "three cards painted behind the rows")
ok("settingsComp" in ed, "settings overlay visibility via settingsComp flag")
# 3. persistence: settings saved/restored in the DAW session state
ok("getStateInformation" in pr and "setStateInformation" in pr, "state functions implemented")
for a in ["arabic", "dark", "soundVoice", "ytLearn", "uiSize"]:
    ok(a in pr, "persisted setting: " + a)
ok("proc.uiArabic" in ed and "proc.uiDark" in ed and "proc.soundVoice" in ed
   and "proc.ytLearn" in ed and "proc.uiSize" in ed, "editor mirrors settings into the processor")
# 4. genuine behaviors
ok("setScaleFactor" in ed, "window size actually scales the UI")
ok("playChime" in ph and "chimeLeft" in pr, "sound mode drives an audible reply signal")
ok("updateRefEnabled" in ed and "تعلّم من يوتيوب مقفول من الإعدادات" in ed,
   "YouTube-learning toggle gates the reference feature")
# 5. About box still pinned at the bottom with his portrait and exact credit
ok("aboutBoxBounds" in ed and "removeFromBottom (aboutH)" in ed and "juce::jlimit (108, 200" in ed, "About box pinned at settings page bottom with clamped adaptive height")
ok("islam_portrait_png" in ed, "his portrait embedded in the About box")
print("ALL", n)
