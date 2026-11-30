# Macross: Eternal Love Song — English translation (PC Engine CD)

An English fan translation of **超時空要塞マクロス 永遠のラヴソング**
(*Choujikuu Yousai Macross – Eien no Love Song*, NCS / Masaya, 1992) for the PC Engine Super CD-ROM².

> **Status: work in progress — no public release yet.** Everything is translated, including subtitles
> for the voiced cutscenes; playtesting is ongoing. See [TODO.md](TODO.md).

## What's translated

| Part | Status |
|---|---|
| Mission dialogue (all 29 missions, victory conditions, battle barks) | ✅ done |
| Mission briefings (all 29) | ✅ done |
| Menus, command windows, system / save-screen messages | ✅ done |
| Unit, pilot and weapon names (status windows) | ✅ done |
| Terrain labels (all 24 graphics) | ✅ done |
| Title-screen logo ("Super Dimension Fortress" / "Eternal Love Song") | ✅ done |
| Attract-mode character / voice-actor cards | ✅ done |
| Staff credits (ending) | ✅ done |
| Voiced cutscenes (intro + all 29 pre-mission scenes) — English subtitles | ✅ done (playtesting) |

Some staff-name romanizations are best guesses; corrections are welcome
(see `translation/credits.txt`).

## Applying the patch (once released)

You need the original Japanese disc image, verified against Redump / No-Intro:

- `Choujikuu Yousai Macross - Eien no Love Song (NTSC-J) [NSCD2014].iso` + `.cue`
- single 2352-byte-sector image, MD5 `464b680b2d4d3a9774069c228dc88f1e`

Apply the `.xdelta` to the `.iso` with xdelta3 (or Delta Patcher), then use the `.cue` from the release
(it points at the patched `.iso`). Tested in **ares**.

## Building from source

Requirements: Python 3.9+. No other dependencies.

```sh
# put (or symlink) the original image into orig/ under its original name,
# or point ELS_SRC_ISO at it
export ELS_SRC_ISO="/path/to/Choujikuu_Yousai_Macross_-_Eien_no_Love_Song_(NTSC-J)_[NSCD2014].iso"
python3 tools/build.py              # -> build/ELS_EN.iso + build/ELS_EN.cue, log in stdout
xdelta3 -e -9 -s "$ELS_SRC_ISO" build/ELS_EN.iso build/ELS_EN.xdelta   # optional: make a patch
```

The first run extracts the data track to `orig/track02_user.bin`. The build checks every limit (line widths,
page cells, block sizes, sprite counts, compressed sizes) and stops with a message if a translation does not fit.

No game data is included in this repository — the script dumps contain the Japanese text only for reference.

## Repository layout

| Path | Contents |
|---|---|
| `translation/` | **The English script.** `NN_OFFSET_stage.txt` (mission dialogue), `briefings.txt`, `menus.txt`, `names.txt`, `credits.txt`, `subtitles.txt` (voiced cutscenes) |
| `script/` | Japanese dump of the original text (`dump.json` = lossless machine-readable dump used by the build) |
| `asm/` | HuC6280 hooks: dialogue ASCII renderer (`$5E60`), briefing / credits caps renderer (`$5F00`), cutscene subtitle engine (`subtitles.asm`) and its resident stubs |
| `font/` | Original 8x12 variable-width font for the dialogue |
| `tools/` | Build, assembler / disassembler, (de)compressors and graphics editors (title, terrain, attract cards) |
| `screens/` | Reference screenshots (Japanese originals and English previews) |
| `docs/TECHNICAL.md` | Reverse-engineering notes: text formats, renderers, compression, memory map |

### Editing the translation

- **Dialogue** (`translation/NN_*.txt`): each Japanese message is followed by a `= ` line with the English.
  `\n` = new line. Max 22 characters per line, 3 lines and 29 cells (2 characters per cell) per page;
  story messages that need more get extra pages automatically. Message `<000>` (victory conditions):
  20 characters per line.
- **Briefings** (`briefings.txt`): capitals only, max 28 characters per line, fixed number of lines per mission.
- **Names** (`names.txt`): capitals, max 8 characters.
- **Credits** (`credits.txt`): exactly 87 lines, max 30 characters, must fit the original byte budget.
- **Subtitles** (`subtitles.txt`): `start end | Japanese | English` per voice line, times in seconds from
  the start of the voice track; the build wraps the English into cards of up to two lines.
- **Graphics text** (title logo, terrain labels, attract cards) is drawn by `tools/title.py`,
  `tools/terrain.py` and `tools/attract.py`; each has a `preview out.png` mode.

## Credits

- Translation and hacking: HornheaDD, with Claude (Anthropic)
- Original game © 1992 Big West / NCS (Masaya). This is an unofficial fan project, not affiliated with
  or endorsed by the rights holders. Please don't distribute patched images.
