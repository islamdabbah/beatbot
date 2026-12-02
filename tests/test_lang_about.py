import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import chatlang as L
n=0
def ok(c,m):
    global n; n+=1; print(("PASS " if c else "FAIL ")+m)
    if not c: sys.exit(1)
ok(L.detect_lang("make me a hijaz beat on D")=="en","English message -> en")
ok(L.detect_lang("اعملي لحن كرد على الري")=="ar","Egyptian Arabic -> ar")
ok(L.detect_lang("عايز hijaz على D شعبي")=="ar","mixed, mostly Arabic -> ar")
ok(L.detect_lang("do a كرد please")=="en","mixed, mostly English -> en")
ok("English" in L.reply_language_instruction("hello there"),"English instruction chosen per message")
ok(L.CREDIT_AR=="تم تطويري من المهندس اسلام دباح","credit text equals his wording")
src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"juce-plugin/Source/PluginEditor.cpp"),encoding="utf8").read()
m=re.search(r'creditText\(\) \{ return juce::String \(juce::CharPointer_UTF8 \("(.*?)"\)\)',src).group(1)
dec=re.sub(r'\\x([0-9A-Fa-f]{2})',lambda x:chr(int(x.group(1),16)),m).encode('latin-1').decode('utf8')
ok(dec==L.CREDIT_AR,"JUCE editor credit string decodes to the same text")
ok('phoneText() { return "01091103633"; }' in src and L.PHONE=="01091103633","phone number verbatim in editor")
m2=re.search(r'greetingText\(\) \{ return juce::String \(juce::CharPointer_UTF8 \("(.*?)"\)\)',src).group(1)
dec2=re.sub(r'\\x([0-9A-Fa-f]{2})',lambda x:chr(int(x.group(1),16)),m2).encode('latin-1').decode('utf8')
ok(dec2==L.GREETING_AR and "ازيك يا إسلام" in dec2,"JUCE greeting decodes to the Python greeting")
ok(L.onboarding_message().endswith(NEWC) if (NEWC:=L.CREDIT_AR) else False,"credit line sits under the greeting")
ok("وتنفيذه" not in src and "وتنفيذه" not in L.CREDIT_AR,"old credit wording gone")
print("ALL",n)
