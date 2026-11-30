# To-do

## Remaining work

- [ ] Subtitles: review timing by ear in every scene (transcripts are machine-made; a few names/terms are
      best guesses, see `translation/subtitles.txt`); test on real hardware / other emulators
- [ ] Ending (track 46, 6.4 min) has no speech detected - check whether the ending song needs lyrics subtitles
- [ ] Full playtest of later missions and briefings (mission 1, briefings, menus, credits, title, attract
      and save screen have been checked; story missions 2–30 only spot-checked)
- [ ] Confirm romanizations of staff names in the credits (e.g. JITSUO SHIBUYA, FUMA YATO) and a few
      character names (RETLARDE, LAPRENTS)
- [ ] Test on other emulators (Mednafen / Beetle PCE) and real hardware (Super CD-ROM² / Duo)

## Release

- [ ] Final `.xdelta` patch + release `.cue`
- [ ] Release README (patching instructions, checksums of the patched image)
- [ ] GitHub release

## Done

- [x] Script dump and lossless round-trip (`tools/extract.py`, `tools/roundtrip.py`)
- [x] Dialogue hook + 8x12 English font; all 29 mission dialogue blocks with pointer remapping
- [x] Mission briefings (caps renderer, boot font loader)
- [x] Menus, command windows, system and save-screen messages
- [x] Unit / pilot / weapon names (29 table copies)
- [x] Terrain labels (16 plain + 8 picture labels)
- [x] Staff credits
- [x] Title logo (tile recompression, swash "Eternal Love Song" subtitle)
- [x] Attract-mode character / voice-actor cards (sprite recompression and re-layout)
- [x] Fixed: dialogue hook overwritten after the first battle (moved hooks to `$5E60`/`$5F00`)
- [x] Cutscene subtitles: Whisper transcripts + translation, subtitle engine for the intro and all 29 scenes
- [x] Villain ボドル・ブラド = **Bodol Burado** (short form ブラド = Burado); **Bodolzaa** (ボドルザー) is the separate Zentradi supreme commander from the movie
