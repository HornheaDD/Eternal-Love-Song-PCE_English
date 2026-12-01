# To-do

## Remaining work

- [ ] Proofreading notes (user reviewing build/ELS_EN_script.txt from tools/dump_en.py; apply in one batch, then rebuild + retest):
      - [S30 40.3s] "created as a warrior race by Protoculture genetics" -> JP 遺伝子工学 = genetic engineering;
        suggested: "More than 500,000 years ago, the Protoculture created them as a warrior race through
        genetic engineering, and they fought on against each other even after the Protoculture fell."
- [ ] Subtitles: review timing by ear in every scene (transcripts are machine-made; a few names/terms are
      best guesses, see `translation/subtitles.txt`); test on real hardware / other emulators
- [x] Ending song (track 46) lyrics subtitled over the staff credits (vocals separated with Demucs, then Whisper);
      the wordless coda after ~298 s has none. Check the lyric timing by ear
- [x] Skipping the intro with RUN while a subtitle showed left 5 subtitle sprites over the title's copyright line
      (only "2." visible) - the engine now stops in the frame the skip is accepted - v18
- [x] Intro: the shot during "but the aliens, who had no culture," (~65 s) - space background and missiles turned
      yellow/orange like a negative in v16 (engine wrote the palette inside the game's vsync wait) - fixed in v17
- [ ] Minor: scene before mission 13, at the cut after "until our withdrawal is ready." the subtitle band shows
      red for a moment (game palette change at the cut) - check whether it is visible in real play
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
