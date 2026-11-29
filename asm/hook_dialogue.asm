; Dialogue glyph hook for Macross ELS (resident program, bank $80 mapped at $4000).
; The game's glyph pass at $5181 reads a 2-byte character into $F9 (first) / $F8 (second),
; points $FA/$FB at the 32-byte cell buffer and calls EX_GETFNT ($E060) with $FF=1 (12x12).
; We replace that JSR with JSR hook. If the first byte is < $80 the "character" is a pair of
; ASCII letters: we draw both into one 16x16 cell from our own 8x12 font, leaving $FA/$FB
; advanced by 24 and rows 12-15 cleared, exactly like the BIOS does.
; The font lives in the text bank (mapped at $A000 while dialogue is drawn), at bank offset $1A10.

        .equ FONT $BA10         ; 96 glyphs (0x20-0x7F) x 12 bytes
        .equ CHR1 $F9
        .equ CHR2 $F8
        .equ BUF  $FA
        .equ PL   $FE           ; left glyph pointer  ($FE/$FF)
        .equ PR   $FC           ; right glyph pointer ($FC/$FD)

        .org $5E60               ; NOT $5E3D-$5E4F: the game keeps a variable at $5E3F-$5E40 (animation scripts)
hook:   LDA CHR1
        BPL ascii
        JMP $E060               ; Shift-JIS: untouched BIOS path

ascii:  CMP #$20                ; control byte (an inline message header) -> blank cell
        BCS ascii2
        LDA #$20
        STA CHR2
ascii2: TMA #$20                ; map the text bank (font at $BA10) - menus may have
        PHA                     ; something else mapped at $A000
        LDA $271F
        TAM #$20
        LDA CHR1
        JSR gptr                ; A = first char -> PR
        LDA PR
        STA PL
        LDA PR+1
        STA PL+1
        LDA CHR2
        JSR gptr                ; second char -> PR
        CLY
row:    LDA (PL),Y
        STA (BUF)
        INC BUF
        BNE r1
        INC BUF+1
r1:     LDA (PR),Y
        STA (BUF)
        INC BUF
        BNE r2
        INC BUF+1
r2:     INY
        CPY #12
        BNE row
        CLA                     ; clear rows 12-15 (8 bytes) like the BIOS
        CLY
clr:    STA (BUF),Y
        INY
        CPY #8
        BNE clr
        PLA
        TAM #$20
        RTS

; A = ASCII code -> PR = FONT + (A-$20)*12   (codes outside $20-$7F draw as space)
gptr:   SEC
        SBC #$20
        CMP #$60
        BCC ok
        CLA
ok:     STA PR
        STZ PR+1
        ASL PR
        ROL PR+1                ; x2
        ASL PR
        ROL PR+1                ; x4
        LDX PR+1
        LDA PR                  ; X:A = x4
        ASL PR
        ROL PR+1                ; x8
        CLC
        ADC PR
        STA PR
        TXA
        ADC PR+1
        STA PR+1                ; x12
        CLC
        LDA PR
        ADC #<FONT
        STA PR
        LDA PR+1
        ADC #>FONT
        STA PR+1
        RTS
