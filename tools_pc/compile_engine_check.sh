#!/bin/sh
# Compile check for the C++ MaqamEngine against JUCE core+audio_basics only.
# Validates the engine code compiles and runs WITHOUT the GUI/WebView2 stack.
# On Linux: works with plain g++ (needs -lpthread -ldl).
# This does NOT validate the VST3/plugin target (needs full JUCE build + SDK).
set -e
cd "$(dirname "$0")"
JUCE=${JUCE_DIR:-/downloads/juce}
cat > /tmp/compdate.cpp <<'CPP'
namespace juce { extern const char* const juce_compilationDate = __DATE__; extern const char* const juce_compilationTime = __TIME__; }
CPP
cat > /tmp/eng_main.cpp <<'CPP'
#include "../juce-plugin/Source/MaqamEngine.h"
#include <juce_audio_basics/juce_audio_basics.h>
#include <cstdio>
int main() {
    auto evs = MaqamEngine::compose(1, 2, 4, {1,4,5,1}, 0, 8, 42);
    int notes = 0; for (auto& e : evs) if (e.vel > 0) notes++;
    printf("events=%zu notes=%d\n", evs.size(), notes);
    return notes > 0 ? 0 : 1;
}
CPP
g++ -std=c++17 -O1 -DJUCE_GLOBAL_MODULE_SETTINGS_INCLUDED=1 -DJUCE_STANDALONE_APPLICATION=1 \
  -DJUCE_USE_CURL=0 -DJUCE_WEB_BROWSER=0 -I"$JUCE/modules" \
  "$JUCE/modules/juce_core/juce_core.cpp" \
  "$JUCE/modules/juce_audio_basics/juce_audio_basics.cpp" \
  ../juce-plugin/Source/MaqamEngine.cpp /tmp/compdate.cpp /tmp/eng_main.cpp \
  -o /tmp/engtest -lpthread -ldl
/tmp/engtest
