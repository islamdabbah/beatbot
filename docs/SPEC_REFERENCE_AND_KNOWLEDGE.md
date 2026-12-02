# Reference analysis and knowledge distillation (spec, Dec 2)
Status labels: TESTED = Linux synthetic only. NOT DONE = designed only.

## A. User-supplied songs (references)
1. Audio in (file he picks, or YouTube he confirmed in the reference loop; YouTube download happens on his PC at analysis time, needs internet then). 
2. `song_profile.profile()` TESTED on synthetic: tempo, section boundaries with relative energy (found 17.2 s and 31.8 s for true 16 s and 32 s), 16-step groove grid, low/mid/high balance, refuses audio under 8 s.
3. NOT DONE: instrument naming per section (needs Demucs stems + a classifier; free options are weak for Arabic instruments such as qanun/oud/riq, expect low accuracy).
4. Reference rules stay as before: only tempo, density, shape and section layout are borrowed; notes always follow the maqam of HIS track (gate enforces this).
5. Result is saved as a local rule with source_type=user_song and the file name, via `knowledge.add_rule`.

## B. Public tutorial knowledge
Pipeline: list channel videos -> pick arrangement tutorials -> get transcripts -> distill rules with provenance -> store in knowledge.json -> ship inside the installer. No internet at runtime.
- `knowledge.py` TESTED: local JSON, every rule carries source_type, source and status. The generator only applies rules with status verified_from_source unless he allows unverified ones.
- Transcript access from the sandbox: BLOCKED. YouTube answers "Sign in to confirm you're not a bot" for transcript requests. Channel video lists work. Not worked around (no cookies, no bot evasion).
- Ways forward: (1) run the same yt-dlp transcript pull on his PC, where it works normally (a small script, then he hands me the text or the JSON); (2) he pastes or exports transcripts; (3) the browser route as him (slow, may hit the same check, uses his session).
- Distillation of Arabic transcripts needs an LLM (internet at build time only) or manual reading; the output is a short rule list reviewed before it is marked verified.

## C. What the 8 channels actually contain (listing seen 8:45, not transcripts)
- @karemmatar: real arrangement teaching (e.g. maqsum rhythm programming, secrets of arrangement, mahraganat phenomenon, Arabic drum kit, live arranging). Best source.
- @negmdaproducer: mix/master tutorials (compressors, limiters, delays), little arrangement.
- @sharp11studio: guitar, sound design, modulation/transpose lessons.
- @ahmedwagdy1, @tamerashour, @esamsassa, @tamerhosny: artist channels (songs, lyric videos, live concerts), not tutorials. Their "arrangement" can only be learned by analyzing the songs themselves (section A), not from transcripts.
- @-elabdproduction: listing not fetched (handle starts with a dash, my command failed).
Candidate Karem Matar videos (IDs from the channel list, titles as listed): Bn87PVK8mlY (Egypt maqsum rhythms), fIru_ubJJBI (mahraganat phenomenon), AQiYSWBupzg and 4Y05oZfKIGM (arrangement secrets/mistakes), npPnbglpw8M (Arabic drum kit), XxfQmjX9NkE (mix through arrangement), kiWdKiFoAg8 / lr1Wudq2BDI (arrangement episodes, live arranging).

## D. Autonomous research workflow (PLAN ONLY, nothing of this loop is built)
Goal: without him sending anything, gather trending songs, full albums, producer methods and platform knowledge, distill, store locally.
1. Discover (build time or optional "update knowledge" button): YouTube trending/charts lists, album playlists, producer channels, tutorial channels. Channel and playlist listing WORKS from my sandbox today (7 of 8 channels listed). Trending/chart pages not tested.
2. Fetch: transcripts and audio are BLOCKED from my sandbox by YouTube's bot check (not bypassed). On his PC yt-dlp normally works but that is unverified here and YouTube can change it at any time. Downloading full albums is a terms-of-service and copyright question; design choice: analyze, keep only DERIVED numbers (tempo, sections, groove grid, band balance), delete the audio, never redistribute it.
3. Analyze songs: `song_profile.profile()` (TESTED synthetic) per song; aggregate per style into ranges (tempo range, section lengths, density, groove grid) = "typical shape" data for each style. Instrument naming: NOT available with free tooling at useful accuracy for Arabic instruments.
4. Distill text knowledge (tutorials, articles): needs an LLM or manual reading; output rules with provenance (`knowledge.add_rule`), status unverified until a human reads them. Mixing methods (compression, EQ moves per genre) come from this path, not from audio analysis.
5. Package: knowledge.json + style stats ship inside the installer as local data. Updating it is a separate optional action that needs internet; the plugin works fully offline with whatever pack it shipped with.
6. Honest limits: aggregate statistics from public songs will describe the average of what was analysed, not the secret method of a producer. "Learning how big platforms work" is text knowledge (docs/articles), not something audio analysis can extract. Quality improvement from this is unproven until a musician listens to the results.
Built today vs plan: BUILT and tested on synthetic audio: song_profile, knowledge store. PLAN: discovery, fetching, aggregation, distillation, knowledge-pack update button.
