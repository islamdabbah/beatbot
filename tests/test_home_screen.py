import os, sys
# Home/welcome screen matching his approved mockup: robot + BEATBOT + credit, tap to enter chat
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ed = open(os.path.join(root, "juce-plugin/Source/PluginEditor.cpp"), encoding="utf8").read()
hdr = open(os.path.join(root, "juce-plugin/Source/PluginEditor.h"), encoding="utf8").read()
cm = open(os.path.join(root, "juce-plugin/CMakeLists.txt"), encoding="utf8").read()
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
ok("robot.png" in cm, "robot asset embedded via BinaryData")
ok("BinaryData::robot_png" in ed, "robot image loaded in the editor")
ok("homeLayer" in hdr and "homeComp" in ed, "home screen components tagged")
ok("homeOpen" in hdr and "showHome" in hdr, "home screen state + toggle")
ok("مساعدك الصوتي في الاستوديو" in ed, "home description (his mockup wording)")
ok("تم تطويري من المهندس اسلام دباح" in ed, "home credit keeps his exact wording")
ok('"01091103633"' in ed, "phone on home screen")
ok("BeatBot v1.0" in ed, "version footer")
ok("updateVisibility" in ed and "settingsComp" in ed and "homeComp" in ed,
   "visibility resolves home vs settings vs main UI")
print("ALL", n)
