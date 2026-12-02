# Mix El Dabbah: master-listener spec, status, and the generative-model path

Status key: TESTED = ran here (Linux sandbox, Python). BUILT-UNTESTED-HERE = code exists, needs his PC. NOT BUILT = spec only.
Nothing below has run inside a DAW or on Windows yet.

## 1. Listen to the whole track (master channel)
| Feature | Status |
|---|---|
| Stem separation (Demucs htdemucs_6s: vocals, bass, drums, guitar, piano, other) | TESTED: real Demucs ran on a 10 s synthetic mix, CPU, in about 15 s. Tones all landed in "other" (expected for synthetic). Real songs not tried. |
| Instrument names and icons per stem | BUILT: only the 6 stem classes. Oud, qanun, ney, accordion, violin are NOT recognised separately (they fall in "other"). A dedicated instrument classifier is NOT BUILT. |
| Per-stem MIDI (basic-pitch) | TESTED on synthetic stems |
| Maqam report | TESTED on synthetic audio (kurd D, hijaz D). Limit: modes that share the same pitch set (kurd on D and dorian on C) are ambiguous; the tool shows candidates. |
| Range gaps (sub, bass, low-mid, mid, high-mid, air) + missing roles + MIDI fill from the style template | TESTED on synthetic audio. Thresholds are heuristic. |
| Out-of-maqam note detection, per instrument | TESTED on a synthetic stem (one foreign note found). Real recordings use maqam-specific intonation; tolerance is 35 cents. |
| Out-of-tune detection per instrument ("tune this one") | TESTED: 35 cents sharp stem reported "40 cents sharp, tune down", in-tune stem passed. Monophonic tracker (pYIN): reliable on vocals, bass, lead; rough on piano and chords (flagged low confidence). |
| Re-check after he tunes ("right / not right") | TESTED as comparison of two captures (before/after). A plugin cannot record by itself: he plays or bounces the region again. |
| Automatic mode: auto-tune stems, re-verify, auto-level, rebalanced mix, fill MIDI | TESTED on synthetic stems. Auto-tune is ONE global pitch shift per stem, not per-note correction. Level targets are rule-based, not a measured reference. |
| Transport control of the DAW | NOT BUILT. VST3 hosts do not allow plugins to drive transport in every DAW. Realistic path: the plugin analyses audio as it plays (he presses play) or a bounced file. |
| Instrument choice from his installed libraries | NOT BUILT. Plugins cannot enumerate other plugins in a portable way. Delivery is MIDI per part with a suggested instrument label; he picks sounds. |

## 2. Reference matching ("make it like song X")
- Profile of any audio (tempo, maqam, band balance, loudness, per-stem levels) and a list of moves from yours toward the reference: TESTED on local files.
- Fetch from YouTube with yt-dlp: BUILT-UNTESTED-HERE. YouTube's bot check blocks our server; on his PC it may work, it may also be blocked. If it fails he can drop an MP3 in.
- Copying a reference's arrangement note-for-note is not done; the tool matches tempo, balance, density and style template.

## 3. Human-sounding performance
- Generated MIDI now carries pitch-bend slides, mod-wheel vibrato, expression, portamento and sustain pedal by default (this was written earlier but was NOT switched on until this round). TESTED: output contains these messages. Whether it sounds human on his instruments is NOT judged; that needs his ears.
- Mouth-played / whistle style and per-instrument ornament libraries: partly (trills, slides); NOT BUILT as separate instrument modes.

## 4. Chat with hummed melody
- Hummed or sung voice message to MIDI plus maqam: TESTED on a synthetic sung-style signal (21 notes, hijaz D). Real voices (breath, vibrato) not tested.
- Text chat, paste, free Gemini or Groq key: earlier chat assistant exists; the new audio hook is a function (`hum_to_midi`), the in-plugin UI for sending voice is NOT BUILT.

## 5. Suno-level generation: honest research
Sources fetched today:
- MusicGen (Meta AudioCraft): recommends 16 GB GPU for medium; small works on smaller GPUs for short clips. https://facebookresearch.github.io/audiocraft/docs/MUSICGEN.html . Instrumental only, short clips, no maqam control; code and weights licences differ, check the model card before any commercial use.
- Stable Audio Open 1.0: up to 47 s stereo from text, trained on CC0/CC-BY/CC-Sampling+ audio; Stability AI Community License (commercial limits). https://huggingface.co/stabilityai/stable-audio-open-1.0
- ACE-Step 1.5: MIT licence, states under 4 GB VRAM, under 10 s per song on an RTX 3090, 10 s to 10 min, LoRA training from a few songs. https://ace-step.github.io/ACE-Step-1.5/ . This is the closest open model to Suno in what it claims. These are the project's own claims; we did not run it.
- YuE: lyrics to full song with vocals; hardware notes list an 8 GB Windows laptop GPU completing songs in low-VRAM mode. https://github.com/multimodal-art-projection/YuE/blob/HEAD/docs/hardware.md . Not run by us.
None of these was run here (no GPU in our sandbox). Arabic-maqam correctness and quarter tones are not something these models are known for; expect Western-tempered output.

Realistic gap vs Suno: Suno is a closed, much larger service; open models are behind it on vocal quality and long-form coherence. ACE-Step is the nearest, and its quality on Arabic styles is unverified.

Best feasible path (design, NOT BUILT):
1. Rule engine decides maqam, tempo, structure, style template and writes the MIDI (correct quarter tones).
2. Optional generative step on his PC (ACE-Step first, with a LoRA trained on his own reference songs): produces a audio sketch for feel and texture only.
3. Our listener (section 1) re-analyses the generated audio: maqam check, out-of-maqam notes, gaps, then the transcribe-to-MIDI step turns the good parts into MIDI he can assign to his instruments.
Needs an NVIDIA GPU with 8 GB or more on his PC; without one it falls back to the rule engine only.

## 6. Dynamic instrumentation + installed-plugin inventory (1:24 and 1:25 notes)
| Feature | Status |
|---|---|
| Per-song instrument plan, count not fixed (6 roles at low density, 12 at full density in the test) | TESTED (logic only; the density value comes from the user or the style, not from judging the song by ear) |
| Scanner of VST3/VST2 in the standard Windows folders | TESTED on a FAKE folder tree on Linux. NOT run on a real Windows machine. Reads VST3 moduleinfo.json for instrument/effect; otherwise guesses from the file name and says so. |
| Matching roles to installed plugins | TESTED on the fake tree. Name keywords only: it cannot see which library is loaded inside Kontakt or similar, and a generic word like "Arabic" can match several roles (the oud plugin also matched qanun and ney in the test). Treat as suggestions. |
| Mix/master chain strictly from installed effects, never a plugin he lacks | TESTED on the fake tree (chain had only the EQ he "owned"; the others became recommendations) |
| "If you had X it would be better" recommendations, free first | BUILT. TDR Nova and TDR Kotelnikov pages were fetched 2 Dec 2026 (https://www.tokyodawn.net/tdr-nova/free/ , https://www.tokyodawn.net/tdr-kotelnikov/Download/). Valhalla Supermassive and LoudMax are from memory, unverified; the chat must say check before downloading. |

## 7. Moving his plugins "with the mouse" inside the DAW: honest research
Sources: pywinauto docs/issues https://pywinauto.readthedocs.io/en/stable/getting_started.html , https://github.com/pywinauto/pywinauto/issues/331 ; REAPER API https://www.reaper.fm/sdk/reascript/reascripthelp ; FL Studio MIDI scripting https://il-group.github.io/FL-Studio-API-Stubs/midi_controller_scripting/plugins/ ; Ableton https://help.ableton.com/hc/en-us/articles/209067009-Automating-plug-in-parameters-that-can-t-be-configured ; VST3 parameters https://steinbergmedia.github.io/vst3_dev_portal/pages/Technical+Documentation/Parameters+Automation/Index.html
- A VST3 plugin cannot control another plugin's knobs; it only controls its own parameters and what the host exposes. So "inside the plugin" cannot move other plugins.
- Mouse/keyboard automation from a separate Windows companion app (pywinauto/UIAutomation or screen-coordinate clicks) can work in principle, but most plugin GUIs draw their own pixels and expose no accessibility tree (pywinauto's own issues describe custom controls not being recognised). That means coordinate clicking and image matching: fragile, per-plugin, breaks with window size or scaling.
- Cleaner paths, per DAW: REAPER has a scripting API that can set FX parameters; FL Studio's MIDI scripting can get/set parameters of third-party plugins; Ableton documents mapping unexposed plugin parameters, but gives no general scripting of third-party plugin GUIs. This needs one adapter per DAW.
- Most reliable: MIDI CC / host-exposed parameter automation (plugin parameters the host lists), no mouse.
- What can be built and tested here: nothing of this, because no Windows, no DAW and no plugins in our sandbox. What can be built for him to test: a REAPER (ReaScript) adapter first, then FL Studio; mouse automation only as a last-resort fallback. NOT BUILT.

## 8. FL Studio adapter (primary target; his DAWs are FL Studio and ACID Pro 10)
- `fl-adapter/device_MixElDabbah.py`: an FL Studio MIDI-scripting device script. It listens for SysEx and can `dump` the plugin and parameter names on the channel rack, and `set` a parameter (0..1) by name or index through plugins.setParamValue. Source of the API: https://il-group.github.io/FL-Studio-API-Stubs/midi_controller_scripting/plugins/ (setParamValue, getParamName, getParamCount; VST parameters can be reached, unused ones have empty names).
- TESTED: only the command logic, against a stub of FL's `plugins` module on Linux (set by name, clamp to 0..1, missing plugin and missing param handled, dump format). NOT RUN inside FL Studio. Open unknowns: whether FL's MIDI port delivers our SysEx to the script, how the plugin sends to that port, and FL Studio version support (global index flag needs API v26).
- ACID Pro 10: NOT researched (unknown whether it has any scripting). Fallback is MIDI CC and the host plugin automation only.

## 9. Consult / approval loop and multi-model analysis (1:40 note)
- Consult loop (`mixeldabbah/consult.py`): the tool proposes maqam, style, tempo and instrument list, asks "what do you think?", revises from his answer, and only an explicit yes sets status "approved". Nothing is written until approved. TESTED: add/remove instrument, faster, explicit yes, unclear answer asks again. Limit: feedback is parsed from a short keyword list (Arabic and English); free text needs the chat LLM with his free key to map it to the same operations. The in-plugin UI for it is NOT BUILT.
- Multiple models together for analysis: already the design. Demucs (separation) + basic-pitch (notes) + pYIN (pitch in cents) + librosa (tempo, tuning) + the chroma/template/Krumhansl voters for maqam. They are combined by the listener; no learned instrument classifier yet.
- YouTube panel: "listen to a YouTube song and produce a similar arrangement" is in the plan as reference_match: fetch with yt-dlp on his PC (NOT tested, blocked from our server) -> profile (tempo, maqam, balance, loudness) -> moves toward the reference -> style template arrangement. It matches tempo, balance and density. It does not copy the reference note for note.

## 10. Reference matching keys to HIS maqam (1:44 rule)
`reference_match.arrange_like()` takes tempo and density from the reference profile but reads the maqam ONLY from the profile of the user's own track; the reference's maqam field is never used. If his track has no detected maqam it stops instead of guessing. TESTED: references in hijaz A, rast C, saba E and nahawand G against a kurd D track all produced output whose pitched notes are 100% inside kurd D (and the hijaz A check confirms the output is not in hijaz). Limit: tested with generated parts, and with profiles written by hand for the references; the real audio-to-profile step is tested separately on local files. Drums are excluded from the pitch check.

## 11. Empty sections: detect, consult, generative fill (1:48 note)
`empty_sections.py`: finds silent stretches of 2 s or more (below -50 dB, also at the start and end), proposes three options (intro like the rest of the song, intro fitting the genre, spoken intro), and generates nothing until he picks one. TESTED on synthetic audio: it found the 0-4 s intro and a 10-13 s middle gap, refused to generate before approval, and both MIDI fills (from his own detected notes, and from the genre template) were 100% inside his kurd D maqam. Limits: "generative" here means rule/template variation, not a neural model; the spoken option only marks the slot and its length, because speech is audio, not MIDI, and we do not generate it; silence thresholds are heuristic and may flag real quiet breaks; the in-plugin UI is NOT BUILT.

## 12. Zero manual instrument placement: what is possible (2:26 requirement)
Requirement: the tool places the instruments and does everything; he assigns nothing.

Finding (third-party documentation, not tested by us): FL Studio's scripting API cannot load a plugin or create a channel (https://github.com/rosasynthesiz/flstudio-mcp , Limitations). It can only set parameters of plugins that are already loaded. So the FL adapter in section 8 cannot satisfy this requirement alone.

Path that does satisfy it, built and tested here: the tool is its own host (`host_render.py`, `pipeline.py`, using the pedalboard library). It scans his installed VST3 plugins (`scan_plugins(probe=True)` loads each one to tell instrument from effect), matches roles to instruments, writes one .mid per part named for its instrument plus manifest.json, plays each part through the matched installed instrument, balances levels, applies the installed-effects chain, and writes per-part WAVs plus mix_master.wav (peak held at -1 dBFS). Parts with no installed instrument are listed in the manifest and are NOT faked; drums are never given to a synth.

TESTED (Linux): with a real free VST3 instrument (Surge XT, downloaded from https://github.com/surge-synthesizer/releases-xt/releases/tag/1.3.4) the pipeline loaded it, rendered the generated kurd D MIDI, mixed, kept peak under -1 dBFS, and re-analysis of the lead render had kurd D among its top 3 maqam candidates (top-1 was mixolydian F, because the generated slides pass through off-scale pitches). With NO plugins installed it wrote the MIDI and listed everything as missing without crashing.

NOT tested / limits:
- Windows, and his real plugins (Kontakt libraries, oud/qanun instruments). Some plugins refuse to load outside a DAW or need a license.
- Each instrument starts on its DEFAULT patch. The tool cannot yet choose a patch by musical meaning. A default Surge patch is not an oud, so the result may sound wrong until patch selection exists.
- Role-to-plugin matching is by name; for oriental instruments it may pick a poor match.
- Mixing and mastering use only his installed effects. If he has none, the mix is left unmastered and the chatbot recommends free ones. A built-in chain exists but is used only with explicit permission (allow_builtin).
- Output is audio plus MIDI. Final stems for his DAW are the WAVs; the .mid files carry the names that show which instrument each is for.
- Still not built: the in-plugin UI and chat, the Windows installer rebuild with these pieces, and any DAW test.

## 13. Plugin wiring, Windows CI, validation (7:23 AM direction)
Settled workflow (user's 2:41-2:42 AM notes, via main): the tool controls his installed plugins, renders outside FL Studio, and hands him WAV + MIDI; he places nothing.
- Python service (`python -m mixeldabbah service`, also `--request-file`): commands ping, scan, listen, empty, propose, reply, deliver, chat. TESTED on Linux with piped JSON (including a bad line and an unknown command, both returned errors instead of crashing). The chat intent step is keyword-based; the free Gemini/Groq key path for free-text is NOT built.
- JUCE side: `Sidecar.h` (runs the Python service in a background thread, one request file per call, replies on the message thread) and a chat panel in the plugin editor (typing, paste, send, "analyze audio" file picker, consult replies). TESTED only as a compile-level syntax check against JUCE 8.0.6 on Linux (genuine: a deliberate error was caught). NOT built into a binary, NOT run, NOT seen on screen. Default command is `py -3 -m mixeldabbah service`, which assumes Python on his PC: bundling Python into the installer is NOT done (torch/demucs make it very large).
- Windows build and validation: `.github/workflows/windows.yml` builds the VST3 on windows-latest with JUCE 8.0.6, runs pluginval (`--strictness-level 5`, per its README), runs the Python tests on Windows, and uploads the artifact. NOT RUN: it needs a GitHub repo and push access that we do not have. A local Linux full build was also tried: it stops at missing X11 headers in this sandbox.
- JUCE 8 licensing: check the JUCE licence terms for how he distributes the plugin before sharing it widely.

## 14. Mouse-automation layer (secondary, NOT BUILT)
Requested by Islam (7:51 AM Dec 2) after he showed a video of an AI tool moving the mouse and clicking inside an editor. Decision: direct control stays primary (own VST3 host, parameter set, MIDI/stems out). Mouse automation is an extra layer for DAW actions with no direct control (e.g. FL Studio or ACID Pro 10 UI, importing the stems into the project).
Plan (all ASSUMED, nothing built, nothing tested):
- Windows only; library candidates pyautogui or pywinauto (pywinauto reads real control handles where the app exposes them, more robust than pixels). Not yet verified for FL Studio or ACID Pro 10, which draw custom UIs, so pixel/template matching is likely.
- Calibration step: user opens the DAW, the tool asks him to click 3-4 reference points / captures template images of target buttons at his screen resolution and DPI scaling; stored per DAW+resolution.
- Safety: visible overlay and a hotkey (Esc) to abort, a dry run that only shows where it would click, never runs while the user is playing audio, no clicks outside the DAW window.
- Honest limits: breaks when the UI layout, theme, scaling or window position changes; slower than direct control; needs the DAW in the foreground; cannot be tested on Linux here, so first test needs his PC or a Windows CI runner with a DAW (none available).
Priority: after the Windows build path (CI artifact, pluginval) is verified.

Addendum to section 14 (7:56 AM): mouse control drives ONE cursor, sequentially, as an ordered step list. No parallel cursors as in his reference video. Still NOT BUILT.

## 15. Modes (stub router built, plan only)
One command per mode runs its whole chain: arrange (listen, consult, arrange, MIDI+stems), mix_master, sound_eng (listen, cleanup, tuning, level), full (arrange+mix+master together). Selectable by chat (keywords) or a start-screen control (UI control NOT built). `service` cmds: plan {mode, content}; chat detects the mode. Content types: music, vocal, podcast, quran. Quran: cleanup/level only; tuning, arrangement and timing steps are removed or refused. TESTED (tests/test_modes.py 9/9, Linux): plan routing and Quran guard. NOT built: executing "cleanup" (denoise/de-ess etc. has no module yet; only the step name exists), a UI start screen, an executor that runs a plan end to end.

## 16. Track layout convention (7:57 AM)
Source: his phrase "ما تركبش تحت بعض": each element on its own track, fixed order, nothing stacked. mixeldabbah/layout.py: music tracks numbered 01.. on top, vocals at the bottom, one track per part, names like "03 Bass". The order INSIDE the music block (percussion, bass, harmony, strings, lead) is OUR ASSUMPTION, a single list to change. TESTED (Linux): ordering and uniqueness, manifest["layout"] written by the pipeline. NOT built: applying this order inside a DAW project (we output MIDI + stems; a DAW project file is not generated; ordering inside FL/ACID would need the mouse layer or him importing in the listed order).

## 17. Chat flow with no vocalist (7:58 AM)
arrangement_flow.py via service cmd "flow": idea in chat (maqam + root required, else it asks; style defaults to classic_tarab and says so) -> 3 option MIDI sets (seeds 7/11/23, no vocal) -> his pick (1/2/3) -> "ميكس وماستر" runs the pipeline on the PICKED option with installed plugins only. State is a dict the plugin stores. TESTED (Linux, 8/8). Limits: options are MIDI only (audio preview needs an installed instrument, not wired into this step), options differ by random seed not by described "feel", free-text idea parsing is keywords only (Gemini/Groq router optional and untested live).

## 18. Delivery: ONE installer file (7:59 AM)
installer/mixeldabbah_installer.iss rewritten: single wizard, VST3 into C:\Program Files\Common Files\VST3 (standard folder; FL Studio and other VST3 hosts find it after a plugin rescan), private Python 3.10 + dependencies copied silently to %ProgramData%\MixElDabbah\python (Sidecar.h looks there first). The old VST2 option was REMOVED: it copied a .vst3 into a VST2 folder and no VST2 build exists. CI (windows.yml) now stages the payload (embeddable Python 3.10.11 + pip --target deps incl. CPU torch/demucs/basic-pitch + engine), installs Inno Setup with choco, compiles, uploads MixElDabbah-Setup.exe. NOTHING of this has run: ISCC compile, silent Python, FL Studio scan are all UNTESTED. Expect a large installer (hundreds of MB, torch). Demucs model weights still download on first use (internet needed once). Windows SmartScreen will warn on an unsigned installer (code-signing costs money, not planned). Guessed details to verify: embeddable-python _pth edit, pip --target with torch extra index, Inno 'x64compatible' directive (Inno 6.3+, choco version unchecked).

## 19. Everything inside one installer (8:16 AM)
Requirement: one plugin, one Next-Next installer like a commercial plugin; nothing else to download or install on his PC. Changes: Demucs weights are staged into the installer by CI (TORCH_HOME payload\models) and copied to %ProgramData%\MixElDabbah\models; mixeldabbah/__init__.py points TORCH_HOME there when that folder sits next to the private python (logic only, Linux-checked). The Microsoft VC++ runtime installer is bundled and run silently by the installer. The "py -3" system-Python fallback was removed from Sidecar.h: if the private Python is missing the plugin shows an "internal engine not found: reinstall" error. basic-pitch ships its model inside its package (assumed from its PyPI layout, unchecked on Windows). STILL OUTSIDE the installer by nature: his own installed VST instruments/effects (we only use what he has), optional free plugin RECOMMENDATIONS (he chooses to download), the YouTube reference fetch and the optional Gemini/Groq chat need internet, the optional generative path (ACE-Step etc.) is NOT bundled. ALL UNTESTED on Windows: CI payload staging, Inno compile, silent VC++ install, offline Demucs load.

Addendum to section 19 (8:17 AM): on his PC only the plugin (in the DAW list) and the uninstall entry in Windows Apps should be visible. No Start Menu group, no desktop icon, no visible folder: private Python, models and the uninstaller live in %ProgramData%\MixElDabbah, which Windows hides by default and the installer also marks hidden (attrib +h). The VST3 itself sits in the standard Common Files\VST3 folder (it must, hosts scan there). ASSUMED, untested: the sidecar python.exe starts without a flashing console window (JUCE ChildProcess is believed to hide it; verify on Windows).

## 20. JUCE UI for modes and chat flow (8:19 AM)
PluginEditor: 4 mode buttons (arrange / mix+master / sound engineering / full), content type box (music, vocal, podcast, Quran), audio picker, Run button, mode hint line. Arrange and Full route chat text to service "flow" (Full auto-runs mix+master after his pick; Arrange refuses mix). Mix+Master and Sound Eng use the picked audio and the "run" command; results listed as step statuses and output file paths in Documents\Mix El Dabbah. STATUS: g++ -fsyntax-only against JUCE 8.0.6 passes; never compiled to a binary, never opened in a window; the Python side of the flow is tested (tests/test_flow_layout.py 10/10). The attached PNG is an HTML MOCK of the layout geometry, NOT a JUCE render. Visual design is still plain; it is not yet the "Mix Up" look (reference not identified, see report).

## 21. Reference confirm loop (8:22 AM)
When arranging "like song X": the tool shows the song NAME, plays it in the plugin's YouTube panel, and asks yes/no. yes -> confirmed, then (and only then) reference_match takes tempo, density and shape; all notes follow the maqam of HIS track. no -> it asks for his own reference (YouTube link, song name or audio file path) and uses that. An unclear answer re-asks and never auto-confirms. Candidates come from his own words or a caller-supplied suggestion; the tool does not invent song names. Code: mixeldabbah/reference_flow.py, service cmd "ref", UI row (name field, find button, yes/no buttons, open-in-YouTube button, title label).
TESTED (Linux, stub resolver): the whole yes/no/own-reference state machine, 10/10 (tests/test_reference_flow.py). NOT tested: the real yt-dlp YouTube lookup (blocked from our sandbox, endpoints change often), audio fetch and profile of the reference, and PLAYING inside the plugin: the embedded player uses JUCE WebBrowserComponent, which is compiled OUT by default (JUCE_WEB_BROWSER=0 in CMakeLists). Turning it on for Windows needs the WebView2 SDK/runtime setup in CI, unverified. Until then the "open in YouTube" button opens the default browser (not inside the plugin). UI code syntax-checks with JUCE_WEB_BROWSER on and off against JUCE 8.0.6; never compiled or run.

## 22. Rename to BeatBot (8:23 AM)
User-visible name is now "BeatBot" (his message 8:23 AM): plugin name in the DAW list (JUCE PRODUCT_NAME, so the bundle is BeatBot.vst3), company name, UI title and chat label, installer (BeatBot-Setup.exe, AppName, uninstall entry, ProgramData\BeatBot), output folder Documents\BeatBot, MIDI track name. Internal names unchanged on purpose: Python package "mixeldabbah", CMake target MixElDabbah (so the build folder is still MixElDabbah_artefacts), C++ class names. NOT checked on Windows: a plugin ID/manufacturer code change can make a DAW treat it as a new plugin; there are no earlier installs, so no migration needed.

## 23. Added Dec 2 (status labels: TESTED = Linux synthetic only; DOCS = from docs; ASSUMED)
- Maqam-match gate (`maqam_gate.py`, service `gate`, auto in `flow` when `vocal` given): TESTED synthetic. Two independent estimators (pYIN, CQT-24 chroma) must agree on tonic+scale set; short (<6 s) or low-evidence input returns no answer; mismatch is regenerated or flagged, never silently delivered.
- Error detection (`error_detect.py`, service `check`): TESTED synthetic. Reliable: clipping, loudness/peak, DC, phase. Indicative only: off-maqam notes, timing drift.
- Finding: librosa.estimate_tuning is wrong on quarter-tone material (-49 cents on a clean rast line); replaced with a 24-TET estimator.
- Taste ranking (`prefs.py`): TESTED; counts with smoothing, not model training.
- Egyptian Arabic: text parsing of dialect phrases TESTED; STT NOT chosen or tested. Per-message language mirroring TESTED (`chatlang.py`).
- WebView2: CI NuGet fetch + installer bootstrapper + registry check written, NEVER RUN (DOCS only for JUCE_WEBVIEW2_PACKAGE_LOCATION). Bootstrapper needs internet at install time.
- Settings/About: JUCE code syntax-checked only. Credit text verbatim: تم تطويري من المهندس اسلام دباح / 01091103633.

## 24. Genre voices (Dec 2, TESTED as MIDI only, never listened to)
`style_voices.py` adds style-specific parts for mahragan/sasa_mahragan (808, stab, hihat), trap/metro_trap/drill (808, hihat rolls, pad), classic_tarab/karem_maqsum (qanun arpeggio), nasheed (pad, daff), shaabi/baladi/saidi (accordion). New song structures: nasheed, trap. All pitches come from the vocal's maqam. Fixed: duplicate "funk" style id shadowed the funk_16 groove; khaleeji/iraqi/dabke now have percussion. Gate bug fixed: quarter-tones are note+pitch-bend, so MIDI must be measured with bends applied.

## 25. REQUIRED Windows-phase items (Dec 2, do not drop)
- JUCE status-line reader: the local service now writes `{"event":"status","text_ar":...}` lines BEFORE its final reply line (cmds: listen_stream, flow, ref, yt_search, and mix/master inside flow). The JUCE sidecar currently expects ONE reply per request, so it must be changed to show each status line in the chat as it arrives and treat the last non-event line as the reply. Not written, not compiled. (STATUS: TODO, required.)
- Tap-a-track selection in the UI, drag-and-drop file zone, DAW-vs-file source switch: drawn in mocks only.
- Listen/stop capture of the DAW's audio exists as code (capture then analyze), never compiled or run.

## 26. Samples / raw-materials library (Dec 2, requirement noted, awaiting his clarification)

His requirement (2:09 voice note, as relayed): after install, BeatBot explores the WHOLE
computer and collects every audio asset: sajat (Egyptian metal percussion hits),
ready loops, drum loops/kits, one-shots. It analyzes them one by one (tempo,
key/maqam, type), takes its time doing it, and builds an indexed local library.
Then during arrangement, when it needs a specific sample or an instrument he does
not have installed, it pulls suitable ones from this library into the project
itself and picks what fits the song by itself.

Status: NOT designed, NOT built, NOT tested. He said he will send a more detailed
clarifying idea; hold heavy design until it arrives.

Open questions to settle from his clarification:
- Where the library lives (per-user folder? rescan on demand?).
- Whether full-disk scanning is opt-in (privacy, time).
- How sampled audio combines with the MIDI output path (sample tracks vs MIDI
  tracks; FL/ACID placement).
- Whether a sample's detected maqam gates its use the way the maqam gate gates
  generated notes (top-priority rule: nothing off his vocal's maqam/tonic).
- License/ownership of found samples: they are his own files, used locally only.

### 26a. Clarifications (Dec 2, 2:15-2:16 PM, from his FL Studio screenshots + voice notes)

- PATTERN OUTPUT: the arrangement comes out as ready-made patterns ("باترن ٢", "باترن ٣"...,
  like FL Studio patterns) that he drops into the project. DAW-AGNOSTIC: works in any DAW,
  not tied to FL. Portable format = one type-1 MIDI file per song section (all parts inside,
  time re-zeroed at the section start, tempo embedded), plus the optional audio stems from
  our own host render. NO host-specific formats (.flp/.score).
- SAMPLES ARE LOCAL-ONLY: NO new sample packs get added or downloaded. BeatBot works only
  with samples already on his computer: it discovers, analyzes and uses those. Same rule as
  instruments.
- SAMPLES UI (from his FL mixer screenshot): every sample listed with its OWN picture next
  to it (waveform thumbnail or type icon), so he can see what exists and what's being used.
  To be included in the samples-section mock when designed.

### 26b. Implemented now (Linux, tested)

- `mixeldabbah/patterns.py`: export_patterns(parts, structure, bpm, outdir) slices a generated
  arrangement into one MIDI file per section, Arabic labels ("باترن ١ (verse)"...).
  Quarter-tone notes keep their pitch-bend channel split. Notes past the last section end
  extend that section rather than being dropped (no silent loss).
- tests/test_patterns.py: 21/21. Checks one pattern per section, notes present, re-zeroed
  start, tempo embedded, no notes lost or duplicated (1215==1215 on kurd G egyptian_classic).
- NOT done: not wired into the arrangement flow's output step, not in the JUCE editor,
  samples discovery/analysis/library not built.

### 26c. Samples scanner built (Linux, tested) + JUCE compile path checked

- `mixeldabbah/samples.py`: local-only scanner. Walks given folders, indexes every audio
  file (wav/mp3/flac/aiff/ogg/m4a) with: duration, type guess (one-shot percussive/melodic,
  loop percussive/melodic, long - via HPSS + onset rate, ESTIMATE), tempo estimate for loops,
  maqam candidates for melodic material (same quarter-tone-aware estimator as analysis.py).
  Broken/empty files are reported with an error, never skipped silently. Index written as JSON.
  Does NOT try to name instruments (e.g. "sajat") - that needs his ear or a trained model.
- tests/test_samples.py: 8/8 on synthetic files (hit, drum loop, melodic loop in hijaz D,
  empty, broken).
- NOT done: whole-disk scan is opt-in design pending (privacy/time); not wired to narration
  or the arrangement's "pull a sample" step; not in the JUCE editor; index UI not built.

- JUCE compile risk check: full VST3/plugin CMake build CANNOT run on this Linux box
  (no X11/GTK dev headers, no Windows SDK, WebView2 is Windows-only). Partial validation
  done instead: MaqamEngine.cpp + juce_core + juce_audio_basics compile clean with g++ and
  the engine runs (tools_pc/compile_engine_check.sh, reproduces the check).
  The full plugin compile remains a REQUIRED Windows-phase item (see section 25) and is
  still the top build risk: PluginProcessor/PluginEditor and the WebView2 UI are uncompiled.

### 26d. Patterns wired into the arrangement flow + samples-scan narration (Linux, tested)

- arrangement_flow.step now exports per-section pattern MIDIs into option<i>/patterns/
  for every generated option and narrates the count ("و 5 باترن جاهزين للتركيب").
  Pattern labels ride in the option state for the UI.
- narrate.scan_stream(roots) narrates the local samples scan live: exploring, count found
  (with unreadable count), per-scan analysis, final tally (one-shots vs loops).
  Empty folders are narrated honestly.
- tests: test_patterns 30/30 (incl. wiring + narration checks), test_chat_revise 9/9,
  test_narrate 16/16, test_flow_layout 10/10, test_pipeline 2/2, test_master 31/31.
- CRITICAL PATH unchanged: the full VST3/plugin compile (PluginProcessor, PluginEditor,
  WebView2) has never been built - that needs the Windows machine session.

### 26e. Playlist-style organization (Dec 2, 2:23 PM, from his FL playlist screenshot)

His requirement: the arrangement output must look like a well-organized FL Studio
playlist on ANY DAW - patterns clearly named and numbered (Pattern 1, Pattern 2...),
tracks clearly named (Kick, Snare, Hihat, 808...), coherent timeline placement,
no messy dump.

Implemented in patterns.py (Linux, tested):
- Pattern files are named "Pattern_01_<section>.mid", "Pattern_02_<section>.mid"...
  (Arabic labels "باترن ١..." kept for narration/UI).
- Drum parts are SPLIT into named instrument tracks inside each pattern MIDI
  (Kick=doum 36, Snare=tak 38, Clap=39, Hihat=42, Open Hat=46, Rim=ka 37, others
  "Perc <note>"), matching how he works in FL.
- Melodic tracks carry clear names (Bass, Harmony, Lead, Strings, 808... via layout.LABEL).
- Full-length per-part MIDIs remain alongside for timeline-accurate placement.
- test_patterns 33/33 incl. checks for playlist filenames and named drum/melodic tracks.

### 26f. Asset selection across three local sources (Dec 2, 2:27 PM clarification)

His clarification: BeatBot ITSELF decides what each arrangement needs and pulls the
best match from what's already on his PC. NO samples bundled in the plugin, nothing
downloaded. Three source types, treated together:
1. loose sample files (sajat, loops, kits - scanner from 26c),
2. installed plugin instruments (instrument_match.py),
3. Kontakt libraries installed on the PC.
Names may be Arabic OR English - handled transparently. The goal is the best result
whatever the source; a guess stays labeled a guess, a missing role is reported, never faked.

Implemented: mixeldabbah/assets.py
- ROLE_ALIASES: bilingual Arabic+English keyword map (عود/oud, قانون/qanun, طبلة/tabla,
  صاجات/sajat, كمان/violin, اورج/organ, مزمار/mizmar...).
- scan_kontakt(roots): indexes .nki/.nkm/.nkb instruments, roles guessed from file and
  folder names and FLAGGED as name-guesses (we cannot see inside NKI files).
- match_assets(needs, kontakt, samples): ranks candidates per role; a Kontakt instrument
  with a name hit outranks loose samples; broken/unreadable samples are never suggested.
- tests/test_assets.py: 11/11 (Arabic+English matching, no false positives, ranking,
  honest empty result for missing roles).

NOT done: not wired into the pipeline's instrument plan yet (pipeline still uses
plugin-only matching); NKI contents unreadable (proprietary format); whole-disk scan
still opt-in design.

### 26g. Playlist look is a standard, not a template (Dec 2, 2:29 PM clarification)

His clarification on the FL screenshot: the organized LOOK is the requirement (named
numbered patterns, named tracks, clean timeline) but the STRUCTURE must adapt to each
song - different songs get different track orders and pattern layouts. Nothing from his
screenshot's structure is hard-coded.

Status vs current design: already aligned. Pattern files come from the song's own
section structure (per style), track set comes from the parts actually generated
(instrument_match.plan_instruments adapts count/roles per style and density), and the
track display order follows layout.order_tracks (music top, vocals bottom). No fixed
track list or pattern count is baked in anywhere. No code change needed.

### 26h. Asset selection wired into the pipeline + samples library mock (Dec 2, 5:00 PM)

- pipeline.deliver() now takes kontakt= and samples= (from assets.scan_kontakt /
  samples.scan_library). For EVERY role it looks up asset candidates: a role matched
  only by the generic sampler fallback still gets told WHICH Kontakt library to load
  (name hit, flagged as a name-guess); a role with no plugin at all falls back to a
  Kontakt library routed through an installed sampler, or reports a matching loose
  sample (sample-triggering render is NOT built - it is reported, not faked).
  Picks land in manifest["asset_picks"] with reasons; missing roles stay missing.
- Focused check + test_pipeline 2/2 (incl. real Surge XT) + test_assets 11/11 all pass.
- Samples library UI mock (beatbot_A_samples.png, HTML, style A): FL-style list, each
  sample with its own waveform thumbnail, name (Arabic + filename), type tag
  (ضربة/لوب/لحني), BPM and maqam estimate for loops, "مستخدمة" marker when the
  arrangement used it, filter chips (الكل، ضربات، لوبات، صاجات، طبول، لحنية) and the
  library totals on top. UI not built in JUCE.

## Addendum to section 14 (Dec 2, evening): user-takeover rule
Islam's rule: while BeatBot drives the mouse, ANY user mouse/keyboard input means
PAUSE and ASK "أكمل أنا ولا هتكمل إنت؟" - if he says he drives, automation stops;
the user always wins. Implemented as mixeldabbah/takeover.py (TakeoverGuard:
listener injected; real pynput hook activates in the Windows mouse layer, which is
still NOT BUILT pending his PC). TESTED (Linux, headless): test_takeover.py 4/4 -
pause+ask on input, resume on continue, stop on user-takes-over, no ask when idle.
