; Briefing font support (resident program, bank $80 at $4000).
;
; bootfont: called from the boot code (replaces JSR $42E5 at $4039, after CD_BASE).
;   Reads common-data sector $7A (which carries our 8x12 font at +$210) into bank $87, then copies
;   glyphs $20-$5E (space, punctuation, digits, A-Z), rows 1-10 only (10 bytes each), into work RAM
;   at $2487-$26FF - a region no game phase uses (checked across boot/intro/title/cutscene/briefing/
;   mission/save/battle states).
;
; bhook: replaces JSR $E060 in every briefing program copy (program+$588 = $7588).
;   Same contract as the BIOS 12x12 call: $F9/$F8 = char, $FA/$FB = 32-byte cell buffer, advances $FA by 24.
;   ASCII pairs are drawn from the capitals font (lower case folded to upper case).

        .equ BFONT $2487
        .equ CHR1 $F9
        .equ CHR2 $F8
        .equ BUF  $FA
        .equ PL   $FE
        .equ PR   $FC

        .org $5F00
bootfont:
        JSR $42E5               ; the call we replaced
        TMA #$40
        PHA
        STZ $FC                 ; sector $00007A
        STZ $FD
        LDA #$7A
        STA $FE
        LDA #$06                ; load via MPR6
        STA $FF
        LDA #$87                ; into bank $87 (unused this early)
        STA $FA
        LDA #$01
        STA $F8
        STZ $F9
        JSR $E009               ; CD_READ
        LDA #$87
        TAM #$40                ; bank $87 at $C000
        LDA #$11                ; src = $C211 (glyph $20, row 1)
        STA $FA
        LDA #$C2
        STA $FB
        LDA #<BFONT
        STA $FC
        LDA #>BFONT
        STA $FD
        LDX #63
bf_g:   CLY
bf_r:   LDA ($FA),Y
        STA ($FC),Y
        INY
        CPY #10
        BNE bf_r
        CLC
        LDA $FA
        ADC #12
        STA $FA
        BCC bf_1
        INC $FB
bf_1:   CLC
        LDA $FC
        ADC #10
        STA $FC
        BCC bf_2
        INC $FD
bf_2:   DEX
        BNE bf_g
        PLA
        TAM #$40
        RTS

bhook:  LDA CHR1
        BPL bh_a
        JMP $E060
bh_a:   PHX
        CMP #$20                ; control byte -> blank cell
        BCS bh_b
        LDA #$20
        STA CHR2
bh_b:   LDA CHR1
        JSR bptr
        LDA PR
        STA PL
        LDA PR+1
        STA PL+1
        LDA CHR2
        JSR bptr
        CLA                     ; row 0 blank
        JSR put
        JSR put
        CLY
bh_r:   LDA (PL),Y              ; rows 1-10
        JSR put
        LDA (PR),Y
        JSR put
        INY
        CPY #10
        BNE bh_r
        CLA                     ; row 11 blank
        JSR put
        JSR put
        CLY                     ; clear rows 12-15 without advancing
bh_c:   STA (BUF),Y
        INY
        CPY #8
        BNE bh_c
        PLX
        RTS

put:    STA (BUF)
        INC BUF
        BNE put1
        INC BUF+1
put1:   CLA
        RTS

; A = char -> PR = BFONT + (c-$20)*10 ; lower case folded, anything else outside $20-$5E -> space
bptr:   CMP #$61
        BCC bp1
        CMP #$7B
        BCS bp1
        SEC
        SBC #$20
bp1:    SEC
        SBC #$20
        CMP #63
        BCC bp2
        CLA
bp2:    STA PR
        STZ PR+1
        ASL PR
        ROL PR+1                ; x2
        LDX PR+1
        LDA PR                  ; X:A = x2
        ASL PR
        ROL PR+1
        ASL PR
        ROL PR+1                ; x8
        CLC
        ADC PR
        STA PR
        TXA
        ADC PR+1
        STA PR+1                ; x10
        CLC
        LDA PR
        ADC #<BFONT
        STA PR
        LDA PR+1
        ADC #>BFONT
        STA PR+1
        RTS
