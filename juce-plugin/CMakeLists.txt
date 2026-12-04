cmake_minimum_required(VERSION 3.22)
project(MixElDabbah VERSION 0.1.0)
if(NOT DEFINED JUCE_DIR)
  set(JUCE_DIR /downloads/juce)
endif()
add_subdirectory(${JUCE_DIR} JUCE)
juce_add_plugin(MixElDabbah
    COMPANY_NAME "BeatBot"
    IS_SYNTH FALSE
    IS_MIDI_EFFECT FALSE
    NEEDS_MIDI_INPUT TRUE
    NEEDS_MIDI_OUTPUT TRUE
    PLUGIN_CODE MxDb
    FORMATS VST3 Standalone
    PRODUCT_NAME "BeatBot"
    NEEDS_WEB_BROWSER TRUE
    NEEDS_WEBVIEW2 TRUE)
juce_generate_juce_header(MixElDabbah)
juce_add_binary_data(BeatBotAssets SOURCES ${CMAKE_CURRENT_SOURCE_DIR}/../assets/islam_portrait.png ${CMAKE_CURRENT_SOURCE_DIR}/../assets/robot.png)
target_sources(MixElDabbah PRIVATE
    Source/PluginProcessor.cpp
    Source/PluginEditor.cpp
    Source/MaqamEngine.cpp)
target_compile_definitions(MixElDabbah PUBLIC
    JUCE_WEB_BROWSER=1 JUCE_USE_WIN_WEBVIEW2_WITH_STATIC_LINKING=1 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
# Arabic UI strings are narrow UTF-8 literals in the sources. Without /utf-8 MSVC decodes them as
# CP1252 and every Arabic label renders as mojibake (his first FL Studio run, Dec 3).
if (MSVC)
    target_compile_options(MixElDabbah PRIVATE /utf-8)
endif()
target_link_libraries(MixElDabbah PRIVATE
    BeatBotAssets
    juce::juce_audio_utils juce::juce_audio_formats juce::juce_gui_extra
    juce::juce_recommended_config_flags juce::juce_recommended_warning_flags)

# ---- automated UI smoke harness -------------------------------------------------------
# Launches the REAL editor (same classes as the VST3), walks every screen, saves real
# screenshots and fails on mojibake / overlap / dead buttons / a hung progress screen.
# Built and run on the Windows CI runner; FL Studio itself cannot be scripted there.
juce_add_console_app(BeatBotUiSmoke PRODUCT_NAME "BeatBotUiSmoke")
target_sources(BeatBotUiSmoke PRIVATE
    Source/PluginProcessor.cpp
    Source/PluginEditor.cpp
    Source/MaqamEngine.cpp
    Source/UiSmoke.cpp)
target_compile_definitions(BeatBotUiSmoke PRIVATE
    JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_STANDALONE_APPLICATION=1
    JUCE_MODAL_LOOPS_PERMITTED=1)   # runDispatchLoopUntil: the harness pumps the message loop while it waits
if (MSVC)
    target_compile_options(BeatBotUiSmoke PRIVATE /utf-8)
endif()
target_link_libraries(BeatBotUiSmoke PRIVATE
    BeatBotAssets
    juce::juce_audio_utils juce::juce_audio_formats juce::juce_gui_extra
    juce::juce_recommended_config_flags juce::juce_recommended_warning_flags)
