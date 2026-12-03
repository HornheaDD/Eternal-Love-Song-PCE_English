; Resident stub piece 2 for the cutscene subtitle engine, at $5FEF (17 bytes free after the briefing hook).
; wrap replaces every JSR $44C9 (sprite table copy) in the scene programs: do the copy, then let the
; engine overwrite its slots. wrap2 is also the tail of stubLoad.
        .org $5FEF
wrap:   JSR $44C9
wrap2:  TMA #$10
        PHA
        LDA #$86                ; engine bank (see asm/subtitles.asm: never $87)
        TAM #$10
        JSR $8000
        PLA
        TAM #$10
        RTS
