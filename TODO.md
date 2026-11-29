# To-do

## Remaining work

- [ ] **Subtitles for the voiced cutscenes** — the intro before the title screen and the cutscenes before
      missions are voice-only (no on-screen text in the original).
  - [ ] Get a Japanese transcript (from a script source, or by speech recognition of the ADPCM/CD-DA audio)
  - [ ] Translate and time the lines
  - [ ] Reverse-engineer the cutscene engine and add a subtitle overlay (needs free VRAM/sprites and a
        timing hook synced to the audio)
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
- [x] Use the official name **Bodolzaa** (ボドル・ブラド in this game) throughout
