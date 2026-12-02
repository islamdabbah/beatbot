# Approved design (frozen Dec 2, 2026, ~10:03)

Islam approved the screens: "شكلهم حلو". Direction A with the current robot is the
approved design. It is the visual reference for every remaining screen and for
the JUCE build. Do not restyle screens or redraw the robot without his approval.

## Robot asset (single source)
- File: `assets/beatbot_robot.svg` (copy in `/downloads/mock/robot.svg` for mocks)
- sha256: c953ab9135f0be0c6b42989c6cf1ffa628e5b7c908321387f307e4d0aaad01bb
- Same robot on ALL screens and states; only size and glow may change.

## Style rules (from the approved mocks, /downloads/mock/common.css + a.html)
- Black and white, premium, simple. Background #0a0a0a, cards #0f0f0f,
  borders #262626, text #f2f2f2, secondary #8a8a8a.
- Selected/active elements are white on black (#fff bg, #000 text).
- Logo: "BEATBOT" wordmark, letter-spaced, with a white dot.
- RTL Arabic-first UI, Egyptian colloquial copy. English allowed only in the
  wordmark and version line.
- Screens approved: home chat (a.html), mode multi-select (c.html), YouTube
  reference grid (d.html), tracks + chat revision (j.html -> beatbot_A_tracks_chat),
  autotune (e/g), load file (beatbot_A_load), listening robot (beatbot_A_e_robot,
  beatbot_A_f_future), settings (k.html), About (l.html), main opening chat (m.html).

## Fixed content
- Credit line everywhere it appears: "تم تطويري من المهندس اسلام دباح" with 01091103633 under it.
- Opening greeting is personal in Egyptian Arabic with the credit line under it.
