# Technical notes

All offsets are into `orig/track02_user.bin` — the 2048-byte user data of the only data track
(track 02, image LBA 3365, 2346 sectors, 4,804,608 bytes) — unless written as `$xxxx` (CPU address).
The resident program is track 0x1000 loaded at `$4000`.

## Text

- Shift-JIS, uncompressed, 2 bytes per character.
- `FF 00` = line break, `FF FF` = end of page (or end of line in briefings/credits), `FF FE` = end of briefing.
- **Mission message blocks** (one per mission, on a 2 KB boundary, starting with ＊勝利条件 victory conditions):
  pages `[event][speaker] text FFFF`; a page without a header continues the same speaker. Block ends
  `FF FF FF 00` / `FF FF 00 00`. The same event id continues a conversation, so story messages can gain pages;
  battle barks are reached by walking forward and must never gain pages (enforced by the build).
- Pointer references remapped by the build: `LDA #lo / STA $9A / LDA #hi / STA $9B` immediates in the mission's
  event code, unit-table bark pointers (`[count][0x10]` + 16-byte records, +0x0C attack, +0x0E eject; table =
  text start − 0x800), and inline-header entry points (`FF 00` + header).
- Block 13 (0x2547FE) is an unused fragment.

## Dialogue renderer

- Glyph pass `$5181` calls BIOS EX_GETFNT (`$E060`, 12x12) into `$2B00`; layout pass `$5008` places 2x2-tile cells
  (VRAM tiles `$610+`, BAT palette E).
- Hook: `JSR $E060` at `$51BC` → `JSR $5E60` (`asm/hook_dialogue.asm`). First byte < `$80` ⇒ an ASCII pair drawn
  from the 8x12 font into one 16-px cell; Japanese still goes to the BIOS.
- The font lives at track 0x3D210 (sector `$7A`), loaded into the text bank (`[$271F]`) at `$BA10` for every
  mission; the intro program also loads sectors 0x77–0x7A, so the font is present on the title and save screens.
- Limits: 22 characters × 3 lines, ≤ 29 cells per page (cell 30, VRAM `$6840`, is clobbered by the blinking
  cursor — the original has the same glitch). Victory conditions: 20 characters per line, ≤ 57 cells.
- **`$5E3D–$5E4F` is not free**: the game writes `$5E3F/$5E40` (animation-script variables) during battles.
  Hooks must lie in `$5E50–$5FFF` (asserted by the build).

## Briefings and credits

- Each mission's briefing is a copy of the same program, loaded to bank `$81` at `$7000`; text at program+`$831`
  (pointer at +`$772`), lines end `FFFF`, briefing ends `FFFE`. Glyph call `JSR $E060` at program+`$588`.
- Hook `bhook` (`asm/hook_briefing.asm`, `$5F00`) draws ASCII pairs from a caps font kept in work RAM at `$2487`,
  loaded at boot by a loader called from `$4039`. Max 28 characters per line.
- Credits: 87 `FFFF`-terminated lines at 0x443DFC–0x444468 (1644 bytes) inside the ending program; its glyph call
  at 0x444FF5 is redirected to `bhook`.

## Program load table

Resident `$5481`, 8-byte entries indexed by `$2721` (1-based): FC, FF, count, –, FE, FD, ptr.
Entry 30 = intro/title (0x445800), 31 = attract (0xA1000), 62 = ending/credits (0x443800).
`ELS_TEST_CREDITS=1 tools/build.py` copies entry 62 over entry 1: a new game plays the opening scene and the
Mission 1 briefing, then the ending (credits + song) instead of Mission 1.

## Names

Status / weapon / pilot names are 8-byte half-width-kana records (voiced kana coded `$80–$98`), 29 identical
copies (signature `b7d8adb320202020dac4d7b08d202020`). 76 names, then weapons at +0x260 with a 9-byte stride
(8 shown). The font is caps-only 8x8 (tile = `$100` + code).

## Graphics compression (resident `$4810` / `$494C`)

- 3-byte header: b0 bit7 = 3-way mode, bits 0–6 = chunk size N; b1/b2 = offset to the literal data
  (b2 bit7 = control stream ends one byte early).
- Control bits MSB first, next byte fetched eagerly: `1` = literal chunk; 2-way `0` = zero chunk;
  3-way `00` = zero, `01` = `$FF` chunk.
- `$4810`: per-tile 32-byte buffer (16 low bytes, 16 high bytes) written as words; end checked per tile.
- `$494C`: natural byte order; 3-way checks the end every 128 bytes, 2-way per control byte.
- `tools/tilecomp.py` implements both; recompression is byte-identical on unmodified data.

## Graphics edits

- **Terrain labels**: 4x2 tiles (256 bytes): 16 plain at 0x1E000 (background 14, text 15, frame 1) and 8 over
  pictures at 0x1D800 (kanji 15 with a 14 shadow).
- **Title logo**: tiles `$200–$32F` compressed at 0x9CB94 (N=2, 3-way), map in `tools/title_map.json`.
  Only tiles used solely inside the edited areas may change (checked); the subtitle stays within x 64–187.
- **Attract cards**: each label is 16x16 sprites, object blocks in the attract program
  (count, `09 7D 45`, then 9 fields × n: flags, x lo/hi, y lo/hi, sprite id, ?, attr, ?); object k shows the
  k-th sprite of the card's segment of a `$494C` stream (N=1, 3-way) at VRAM `$6000`. Streams at 0xBD219,
  0xBD726, 0xBDDFE, 0xBE0A4. Labels must end by screen x = 232.

## Save states (ares v148, uncompressed) — for debugging

Work RAM at 0x25B, VRAM at 0x2689, super-RAM banks `$68–$7F` at 0x12A45, CD-RAM `$80–$87` at 0x242A87.

## Cutscene subtitles

The voiced scenes (intro = load-table entry 30, pre-mission scenes = entries 32-61) and the ending (entry 62,
staff credits over the vocal song on track 46: lyrics subtitled) are separate programs run at
`$6000` (bank `$81`) that play one CD-DA voice track each (`CD_PLAY` parameters are always copied to `$2730`
first; track 13 is the post-scene music). Pictures are BG in a 128x32 BAT; the letterbox borders are opaque
32x64 sprites (pattern `$3D0`). The per-frame sprite table is built in work RAM `$3600` and copied to VRAM
`$7F00` by resident `$44C9`.

- **Engine** (`asm/subtitles.asm`, 4 KB block at sector 0x894): runs in CD-RAM bank `$86` (mission data that
  every mission reloads; no scene program maps it) mapped at `$8000`. Not `$87`: its unit table keeps the
  persistent roster between missions (rows `$C280/$C300/$C380/$C800/$C880/$CF80`, slots 0-20 = level,
  experience, unit type, pilot), which the save screen and the next mission read. Resident stubs (`asm/sub_stubs.asm` at `$5EE4`, `asm/sub_wrap.asm` at `$5FEF`):
  the scene's start-up `JSR $E009` (gfx read) -> `stubLoad` (do the read, load the engine, init); every
  `JSR $44C9` -> `wrap` (copy, then engine tick); every `JSR $E07B` (BIOS vsync wait) in the program's main
  page `$6000-$7FFF` -> `wrap2` (the engine does the wait itself, then ticks only if no sprite-table copy ran
  that frame, i.e. inside the scene's hold loops - otherwise subtitles froze there and then raced to catch up).
  The engine tells the two entries apart by the VDC register shadow `$F7` (`$13` right after `$44C9`), and
  preserves X/Y. Upper-bank routines are not hooked: the intro calls `JSR $9FEE` (which waits) before the
  engine is loaded.
- **init** identifies the scene by a rotate-add hash of `$6000-$603F` and reads its subtitle block to `$9000`
  (CD_READ local mode: length in bytes). **tick** starts the clock when `$2730` = the scene's voice MSF, counts
  frames with the BIOS vsync counter `$2241`, renders a card (8x12 font, up to 2 lines) into 32x32 sprite
  patterns, and while a card is up rewrites the whole VRAM sprite table: text sprites first, black fills
  (the game's border pattern) for the other band columns, then the game's entries (minus everything with its
  top inside the band: the bottom border, the title screen's copyright line). One text column is re-uploaded
  every frame, because the game rewrites some "free" blocks (never shown) with its own data.
  Any other CD_PLAY (scene end / skip) stops it. The intro is skipped differently (RUN in its main loop: check
  at `$6415` after the wait at `$6408`, then CD_PAUSE): the engine recognises that wait by its return address on
  the stack and stops in the same frame, otherwise its last sprite-table update stays on the title screen (the
  title never copies its sprite table again).
- **VRAM**: text sprites need free 4-cell blocks; `tools/subs_vram.json` lists them per scene, measured from
  emulator snapshots of every scene (VRAM never shown on screen and never changing near the card's time).
  Scenes 30, 43, 46 and 61 stream graphics, so they have a timeline of free blocks instead of a fixed list
  (for the intro, rewritten-but-never-shown blocks count as free, `REWRITE_OK`). The ending loads pictures over
  old ones all the time, so there a block counts as free while it is not shown within 3 s and the game reloads
  it before showing it again (`RELOAD_OK`). Its credits scroll above screen line 192, so they never meet the band. The number of free blocks k
  limits the line width to 4k characters (max 28); lines shift off-centre to fit the free columns if needed.
  Long lines are split into cards by a best-split search (even lengths, breaks at punctuation, no tiny cards);
  `~` in the English is a space that never breaks.
- `translation/subtitles.txt` holds the timed lines (Whisper large-v3 transcripts of the voice tracks,
  corrected and translated; the song's vocals were first separated from the music with Demucs `htdemucs`,
  Whisper finds almost nothing in the full mix); `tools/subs.py` wraps them into cards and builds everything.
