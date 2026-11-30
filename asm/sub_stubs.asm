; Resident stubs for the cutscene subtitle engine (asm/subtitles.asm). Two separate pieces (assembled
; separately) in the last free bytes of the resident program.

; ---- piece 1 at $5EE4 (28 bytes free after the dialogue hook)
; stubLoad replaces the scene program's start-up JSR $E009 (its graphics read; parameters already set).
        .org $5EE4
stubLoad: JSR $E009
        TII engpar,$20F8,8      ; CD_READ parameters for the engine block
        JSR $E009
        JMP $5FF2               ; wrap2 (piece 2): map bank $87 and call the engine (state 0 = init)
engpar: .db 2,0,$87,0,0,ESEC_MID,ESEC_LO,4   ; al=2 sectors, bl=bank $87, sector 00:mid:lo, dh=4 (via MPR4)
