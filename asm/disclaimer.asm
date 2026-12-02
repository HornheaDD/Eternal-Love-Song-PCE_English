; Boot disclaimer screen (English patch), shown once at power-on before the intro.
;
; Lives in the free tail of common-data sector $7A (after the 8x12 font at +$210), which bootfont
; (asm/hook_briefing.asm) has just read into bank $87 and mapped at $C000 (MPR6). bootfont ends with
; JMP boot2 (asm/disclaimer_stub.asm, resident $5E50), which calls disc and then restores MPR6.
; At this point the boot code has set the screen mode (256 px, 64x32 BAT) and cleared VRAM; right after it
; the game's main loop ($43D9) turns the display off and resets scroll / IRQ state itself, so we only have
; to clear VRAM again when done.
;
; The screen is pre-rendered by tools/disclaimer.py (BAT + tiles, VRAM image from address 0) and stored in
; free sectors at the end of the data track; CD_READ copies it straight into VRAM.
; Constants from tools/disclaimer.py: DSEC_MID / DSEC_LO (first sector), DSECS (sector count),
; MAXF (frames shown without a button press).

        .equ VREG  $F7          ; BIOS shadow of the selected VDC register
        .equ JOYT  $222D        ; BIOS: pad 1 buttons newly pressed
        .equ MINF  90           ; frames before I / II / RUN can skip (1.5 s)

        .org $C690
disc:   STZ $220C               ; BIOS scroll shadows -> 0
        STZ $220D
        STZ $2210
        STZ $2211
        STZ $0402               ; BG palettes 0-4 (text + picture), colours 0-79
        STZ $0403
        TIA pal,$0404,160
        STZ $FC                 ; CD_READ: sector 00:mid:lo
        LDA #DSEC_MID
        STA $FD
        LDA #DSEC_LO
        STA $FE
        LDA #$FF                ; to VRAM, length in sectors
        STA $FF
        LDA #DSECS
        STA $F8
        STZ $FA                 ; VRAM address 0
        STZ $FB
        JSR $E009
        JSR $E08A               ; EX_BGON
        JSR $E096               ; EX_DSPON
        STZ cnt
        STZ cnt+1
wt:     JSR $E07B               ; EX_VSYNC
        INC cnt
        BNE w0
        INC cnt+1
w0:     LDA cnt+1               ; I / II / RUN skip once MINF frames have passed
        BNE w1
        LDA cnt
        CMP #MINF
        BCC w2
w1:     LDA JOYT
        AND #$0B
        BNE wend
w2:     LDA cnt+1               ; ... otherwise MAXF frames
        CMP #>MAXF
        BNE wt
        LDA cnt
        CMP #<MAXF
        BNE wt
wend:   JSR $E099               ; EX_DSPOFF
        JSR $E07B
        STZ $0402               ; colours 0-79 back to black
        STZ $0403
        LDX #80
clr:    STZ $0404
        STZ $0405
        DEX
        BNE clr
        JMP $42E5               ; the boot code's VRAM clear, then back to boot2

pal:    .db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0   ; colours 0-79, set by tools/disclaimer.py
        .db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
        .db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
        .db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
cnt:    .db 0,0
