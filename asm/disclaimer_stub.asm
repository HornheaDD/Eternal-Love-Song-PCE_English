; Boot disclaimer: resident stub (tools/disclaimer.py). bootfont (asm/hook_briefing.asm) ends with
; PLA / TAM #$40 / RTS; the build turns that into JMP boot2, so the disclaimer runs while bank $87
; (sector $7A with the font and the disclaimer code) is still mapped at $C000.
        .org $5E50
boot2:  JSR $C690
        PLA
        TAM #$40
        RTS
