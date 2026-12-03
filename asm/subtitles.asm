; Cutscene subtitle engine for Macross ELS (English patch).
;
; Lives in CD-RAM bank $86 (mission data, reloaded by every mission; no scene program maps it) and
; runs with that bank mapped at $8000 (MPR4) by the resident stubs in sub_stubs.asm:
;   stubLoad - replaces the scene program's first JSR $E009 (graphics load at program start): does that read,
;              reads this 4 KB engine block into bank $86, calls $8000 (state 0 -> init)
;   NOT bank $87: its unit table holds the persistent roster between missions (rows $C280/$C300/$C380/
;   $C800/$C880/$CF80 for slots 0-20: level, experience, unit type, pilot; copied to the save file and
;   carried into the next mission). Loading the engine there corrupted units after the first cutscene.
;   wrap     - replaces every JSR $44C9 (per-frame copy of the sprite table $3600 -> VRAM $7F00) in the scene
;              program: does the copy, then calls $8000 (tick)
; init identifies the scene by a checksum of its program bytes $6000-$603F and reads that scene's subtitle
; block to $9000. tick waits until the program asks for the scene's voice track (the CD_PLAY parameters
; are copied to $2730 before every CD_PLAY), then counts frames with the BIOS vsync counter $2241 and shows
; each subtitle by overwriting sprite-table slots 8-15 in VRAM (the bottom black border sprites, or unused)
; with eight 32x32 sprites forming a black 256x32 band at screen y 192-223 holding up to two text lines.
; When the program plays anything else (scene end / skipped: track 13), the subtitles stop.
;
; Scene block at $9000 (built by tools/subs.py):
;   +0..2  voice MSF (as in $2730..$2732)      +3 number of events
;   +4,+5  address of the event table          +6.. blocks: 4 bytes each (VRAM addr lo/hi, SAT pattern lo/hi);
;                                                  block 0 = all black, used by columns without text
;   event (14 bytes): start frame (2), end frame (2), draw-command address (2), block index per column (8)
;   draw commands: row, byte column, length, chars ... ; $FF ends

        .equ CLK   $2241        ; BIOS vsync counter
        .equ MSFV  $2730        ; copy of the last CD_PLAY parameters (start M, S, F)
        .equ SD    $9000        ; scene block
        .equ SATB  $9A00        ; new sprite table built here (512 bytes)
        .equ BM    $9C00        ; text bitmap, 32 bytes x 32 rows (1 bit per pixel, MSB left)
        .equ VREG  $F7          ; BIOS shadow of the selected VDC register
        .equ P     $1A          ; zero-page temporaries (saved and restored)
        .equ Q     $1C
        .equ G     $1E
        .equ D     $20
        .equ T     $22

        .org $8000
        JMP main
state:  .db 0                   ; 0 fresh, 1 waiting for the voice track, 2 running, 3 off
last:   .db 0
elo:    .db 0
ehi:    .db 0
evi:    .db 0
shown:  .db 0
col:    .db 0
tmp:    .db 0,0
satt:   .db 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0
        .db 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0

; Entered from two kinds of call sites (both through wrap2):
;   after the sprite-table copy (wrap, replaces JSR $44C9): the copy leaves VDC register $13 selected
;   in place of the BIOS vsync wait (replaces JSR $E07B): do that wait here; then run only when the game
;   did no sprite-table copy since the previous wait (a hold loop), so subtitles keep running there too.
; X and Y are preserved (the game's wait loops count in them).
main:   PHX
        PHY
        TSX                     ; intro program: text print at $7B07 (rerouted to wrap2)?
        LDA $2107,X             ; stack: Y, X, wrap2 return, MPR4, game return ($7B09)
        CMP #$7B
        BNE m0
        LDA $2106,X
        CMP #$09
        BNE m0
        LDA $7B42               ; '@' (copyright sign) of the intro's copyright string
        CMP #$40
        BNE m0
        JSR tprint
        BRA mout
m0:     LDA $2106,X             ; palettes 14/15 about to be set (LDA #$E0 / STA $0402 at $6454 or
        CMP #$56                ; $6DB4, rerouted): also set palette 13
        BNE m01
        LDA $2107,X
        CMP #$64
        BNE m02
        LDA $645F               ; ... followed by TIA $BC75,$0404,$40
        BRA m03
m01:    CMP #$B6
        BNE m02
        LDA $2107,X
        CMP #$6D
        BNE m02
        LDA $6DBF
m03:    CMP #$75
        BNE m02
        JSR palset
        BRA mout
m02:    LDA state
        BEQ mgo                 ; fresh: init (called by stubLoad)
        LDA VREG
        CMP #$13
        BEQ msat
        JSR $E07B               ; the game's vsync wait
        JSR skipck
        LDA satf
        STZ satf
        BNE mout                ; a sprite-table copy ran this frame: nothing to do
        BRA mgo
msat:   LDA #1
        STA satf
        LDA #2                  ; select the VRAM data register (as our uploads do), so that the next entry
        STA VREG                ; from a vsync wait is never taken for one after the sprite-table copy
        STA $0000
mgo:    LDX #0
sv:     LDA P,X
        PHA
        INX
        CPX #10
        BNE sv
        LDA state
        BNE m1
        JSR init
        BRA mx
m1:     CMP #3
        BEQ mx
        JSR tick
mx:     LDX #9
rs:     PLA
        STA P,X
        DEX
        BPL rs
mout:   PLY
        PLX
        RTS
; The intro is skipped with RUN by its main loop (after the wait at $6408: LDA $222D / AND #8 at $6415,
; ignored in phase $2741 = 8) with a CD_PAUSE, not a CD_PLAY. Stop here, in the same frame: otherwise the last
; sprite-table update (with the card) stays on screen, as the next screen never copies its sprite table again.
; Stack: skipck return, Y, X, wrap2 return, MPR4, then the game's return address ($640A for the $6408 call).
skipck: TSX
        LDA $2108,X
        CMP #$0A
        BNE sk
        LDA $2109,X
        CMP #$64
        BNE sk
        LDA $6415               ; the intro's RUN check really follows
        CMP #$AD
        BNE sk
        LDA $6416
        CMP #$2D
        BNE sk
        LDA $2741
        CMP #8
        BEQ sk
        LDA $222D
        AND #8
        BEQ sk
        LDA #3
        STA state
sk:     RTS
; Do the game's print (its parameters are set), then the pieces of ttab (built by tools/subs.py:
; length, string lo/hi, BAT address lo/hi, palette<<4; 0 ends).
tprint: JSR $5390
        CLX
cr1:    LDA ttab,X
        BEQ cr2
        STA $98
        LDA ttab+5,X
        STA $99
        LDA ttab+1,X
        STA $96
        LDA ttab+2,X
        STA $97
        LDA ttab+3,X
        STA $18
        LDA ttab+4,X
        STA $19
        PHX
        JSR $5390
        PLX
        TXA
        CLC
        ADC #6
        TAX
        BRA cr1
cr2:    RTS
palset: LDA #$D0                ; VCE colour $D0 = BG palette 13
        STA $0402
        STZ $0403
        TIA tpal,$0404,32
        LDA #$E0                ; what the replaced instructions did
        STA $0402
        RTS
satf:   .db 0
rcol:   .db 0
rcnt:   .db 0

; ---------------------------------------------------------------- init
init:   STZ Q
        STZ Q+1
        CLX
ck:     ASL Q                   ; Q = rol16(Q) + byte
        ROL Q+1
        LDA Q
        ADC #0
        CLC
        ADC $6000,X
        STA Q
        BCC ck1
        INC Q+1
ck1:    INX
        CPX #$40
        BNE ck
        CLX
        LDY dir
ds:     CPY #0
        BEQ notf
        LDA dir+1,X
        CMP Q
        BNE dn
        LDA dir+2,X
        CMP Q+1
        BNE dn
        LDA dir+3,X
        STA $FD
        LDA dir+4,X
        STA $FE
        LDA dir+5,X             ; local-address mode: length in bytes = sectors * $800
        ASL A
        ASL A
        ASL A
        STA $F9
        STZ $F8
        STZ $FC
        STZ $FF                 ; local address mode
        STZ $FA
        LDA #$90
        STA $FB                 ; -> $9000
        JSR $E009
        LDA #1
        STA state
        RTS
dn:     TXA
        CLC
        ADC #5
        TAX
        DEY
        BRA ds
notf:   LDA #3
        STA state
        RTS

; ---------------------------------------------------------------- tick
msfeq:  LDA MSFV                ; Z=1 if the last CD_PLAY was our voice track
        CMP SD
        BNE mq
        LDA MSFV+1
        CMP SD+1
        BNE mq
        LDA MSFV+2
        CMP SD+2
mq:     RTS

tick:   LDA state
        CMP #2
        BEQ run
        JSR msfeq
        BNE tx
        LDA CLK
        STA last
        STZ elo
        STZ ehi
        STZ evi
        STZ shown
        LDA #2
        STA state
tx:     RTS

run:    JSR msfeq
        BEQ r1
        LDA #3
        STA state
        RTS
r1:     LDA CLK
        TAX
        SEC
        SBC last
        STX last
        CLC
        ADC elo
        STA elo
        BCC ev
        INC ehi
ev:     LDA evi
        CMP SD+3
        BCS tx
        JSR evptr
        LDA shown
        BEQ ns
        LDY #2                  ; shown: past its end?
        LDA elo
        CMP (P),Y
        INY
        LDA ehi
        SBC (P),Y
        BCC refresh
        STZ shown
        INC evi
        BRA ev
ns:     CLY                     ; not shown: reached its start?
        LDA elo
        CMP (P),Y
        INY
        LDA ehi
        SBC (P),Y
        BCC tx
        LDY #2                  ; already past its end (long stall): skip it
        LDA elo
        CMP (P),Y
        INY
        LDA ehi
        SBC (P),Y
        BCC dr
        INC evi
        BRA ev
dr:     JSR render
        LDA #1
        STA shown
        ; fall through
refresh: LDA #2                 ; re-upload two text columns per frame, in turn (the game may overwrite
        STA rcnt                ; "free" blocks with its own data)
rf0:    LDX #8
rf1:    LDA rcol                ; next column that holds text
        INC A
        AND #7
        STA rcol
        STA col
        JSR colmap
        BNE rf2
        DEX
        BNE rf1
        BRA putsat              ; no text columns
rf2:    ASL A
        ASL A
        TAX
        LDA SD+6,X
        STA G
        LDA SD+7,X
        STA G+1
        JSR upcol
        DEC rcnt
        BNE rf0
putsat: LDA satf                ; entered from a vsync wait (satf 0): leave the VCE alone - the game often
        BEQ pal1                ; sets the palette address before the wait and uploads colours right after
        LDA #$F1                ; sprite palette 15: colour 1 black, colour 2 white
        STA $0402
        LDA #$01
        STA $0403
        STZ $0404
        STZ $0405
        LDA #$FF
        STA $0404
        LDA #$01
        STA $0405
pal1:   ; find the game's black border sprite (pattern $3D0) to copy its attributes for column fills
        STZ mfound
        JSR g0
fm:     LDY #4
        LDA (G),Y
        CMP #$D0
        BNE fm1
        INY
        LDA (G),Y
        CMP #$03
        BNE fm1
        INY
        LDA (G),Y
        STA mattr
        INY
        LDA (G),Y
        STA mattr+1
        INC mfound
        BRA fm2
fm1:    JSR gnext
        BNE fm
fm2:    LDA #<SATB              ; build the new table at SATB
        STA D
        LDA #>SATB
        STA D+1
        STZ T                   ; entries written
        ; 1) our text sprites
        STZ col
sp1:     JSR colmap
        BEQ sp1n
        JSR emitcol
sp1n:    INC col
        LDA col
        CMP #8
        BNE sp1
        ; 2) border fills for the columns without text
        LDA mfound
        BEQ ss3
        STZ col
sp2:     JSR colmap
        BNE sp2n
        JSR emitfill
sp2n:    INC col
        LDA col
        CMP #8
        BNE sp2
        ; 3) fills under the text columns (lines 224-255, 32x32), if the table has room for them
        LDA mfound
        BEQ ss3
        JSR gcount              ; A = number of game entries we keep
        CLC
        ADC T
        STA tmp                 ; + entries so far
        STZ col                 ; + text columns
sc1:    JSR colmap
        BEQ sc2
        INC tmp
sc2:    INC col
        LDA col
        CMP #8
        BNE sc1
        LDA tmp
        CMP #65
        BCS ss3                 ; no room: skip them (only overscan lines show the picture)
        STZ col
ss4:    JSR colmap
        BEQ ss4n
        JSR emitlow
ss4n:   INC col
        LDA col
        CMP #8
        BNE ss4
        ; 4) the game's sprites, without empty entries and without its own bottom border
ss3:    JSR g0
ss3a:   JSR gkeep
        BCC ss3s
        LDA T
        CMP #64
        BEQ ss3s
        CLY
ss3d:   LDA (G),Y
        STA (D),Y
        INY
        CPY #8
        BNE ss3d
        JSR dadv
ss3s:   JSR gnext
        BNE ss3a
sp5:     LDA T                   ; 5) clear the rest
        CMP #64
        BEQ sp6
        CLY
        CLA
sp5a:    STA (D),Y
        INY
        CPY #8
        BNE sp5a
        JSR dadv
        BRA sp5
sp6:     CLA
        LDX #$7F
        JSR mawr
        TIA SATB,$0002,512
        LDA #$13                ; SATB = $7F00: schedule the sprite-table DMA for the next vblank (as the
        STA VREG                ; game's copy does; matters in hold loops, where the game does no copy)
        STA $0000
        STZ $0002
        LDA #$7F
        STA $0003
        LDA #2                  ; leave the data register selected ($F7 = $13 would read as "after $44C9")
        STA VREG
        STA $0000
        RTS

g0:     LDA #$00                ; G = $3600 (the game's sprite table), X = 64 entries
        STA G
        LDA #$36
        STA G+1
        LDX #64
        RTS
gnext:  LDA G                   ; G += 8, DEX (Z set at the end)
        CLC
        ADC #8
        STA G
        BCC gn1
        INC G+1
gn1:    DEX
        RTS
dadv:   LDA D                   ; D += 8, T++
        CLC
        ADC #8
        STA D
        BCC da1
        INC D+1
da1:    INC T
        RTS
colmap: LDA col                 ; A = block index of column col in the current event (Z if no text)
        CLC
        ADC #6
        TAY
        LDA (P),Y
        RTS
emitcol: LDA col                ; copy satt[col] (8 bytes)
        ASL A
        ASL A
        ASL A
        TAX
        CLY
ec1:    LDA satt,X
        STA (D),Y
        INX
        INY
        CPY #8
        BNE ec1
        JMP dadv
emitfill: LDA #$00              ; y = 256 (screen 192), x = 32 + 32*col, pattern $3D0, attr = the border's
        STA (D)
        LDY #1
        LDA #$01
        STA (D),Y
        LDA col
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        CLC
        ADC #32
        INY
        STA (D),Y
        LDA #0
        ADC #0
        INY
        STA (D),Y
        INY
        LDA #$D0
        STA (D),Y
        INY
        LDA #$03
        STA (D),Y
        INY
        LDA mattr
        STA (D),Y
        INY
        LDA mattr+1
        STA (D),Y
        JMP dadv
gkeep:  LDY #1                  ; C=1 if the game entry at G is kept
        LDA (G),Y               ; y hi
        BNE gk2
        LDA (G)                 ; y < 16: off screen (empty)
        CMP #16
        RTS                     ; C = (y >= 16)
gk2:    CLC                     ; y >= 256 (top at screen line 192 or below): inside our band -> dropped
        RTS                     ; (the bottom border, and e.g. the title screen's copyright line)
gcount: JSR g0                  ; A = number of kept game entries
        STZ tmp+1
gc1:    JSR gkeep
        BCC gc2
        INC tmp+1
gc2:    JSR gnext
        BNE gc1
        LDA tmp+1
        RTS
emitlow: JSR emitfill           ; a fill at y = 288 (screen 224), 32x32
        LDA D                   ; (emitfill advanced D by 8: patch the entry just written)
        SEC
        SBC #8
        STA Q
        LDA D+1
        SBC #0
        STA Q+1
        LDA #$20                ; y = $120 = 288
        STA (Q)
        LDY #1
        LDA #$01
        STA (Q),Y
        LDY #7
        LDA (Q),Y
        AND #$CF                ; CGY = 1 (32 tall)
        ORA #$10
        STA (Q),Y
        RTS
mfound: .db 0
mattr:  .db 0,0


evptr:  LDA SD+4                ; P = event table + evi*14
        STA P
        LDA SD+5
        STA P+1
        LDX evi
ep1:    CPX #0
        BEQ ep2
        LDA P
        CLC
        ADC #14
        STA P
        BCC ep3
        INC P+1
ep3:    DEX
        BRA ep1
ep2:    RTS

mawr:   STA tmp                 ; VRAM write address = X:A, then select the data register
        LDA #0
        STA VREG
        STA $0000
        LDA tmp
        STA $0002
        STX $0003
        LDA #2
        STA VREG
        STA $0000
        RTS

; ---------------------------------------------------------------- render
render: STZ BM
        TII BM,BM+1,1023
        LDY #4                  ; draw commands
        LDA (P),Y
        STA Q
        INY
        LDA (P),Y
        STA Q+1
cmd:    LDA (Q)
        CMP #$FF
        BNE cmd1
        JMP cdone
cmd1:   STA D                   ; D = BM + row*32 + column
        STZ D+1
        LDX #5
sh:     ASL D
        ROL D+1
        DEX
        BNE sh
        LDY #1
        LDA (Q),Y
        CLC
        ADC D
        STA D
        LDA D+1
        ADC #>BM
        STA D+1
        INY
        LDA (Q),Y
        STA T                   ; characters left
        LDA Q
        CLC
        ADC #3
        STA Q
        BCC chr
        INC Q+1
chr:    LDA T
        BNE chr0
        JMP cmd
chr0:
        LDA (Q)                 ; G = font + (c - 32) * 12
        SEC
        SBC #32
        STA G
        STZ G+1
        ASL G
        ROL G+1
        ASL G
        ROL G+1                 ; *4
        LDA G
        STA T+1
        LDA G+1
        PHA
        ASL G
        ROL G+1                 ; *8
        LDA G
        CLC
        ADC T+1
        STA G
        PLA
        ADC G+1
        STA G+1                 ; *12
        LDA G
        CLC
        ADC #<font
        STA G
        LDA G+1
        ADC #>font
        STA G+1
        LDA D                   ; copy 12 rows, 32 bytes apart
        PHA
        LDA D+1
        PHA
        CLY
gr:     LDA (G),Y
        STA (D)
        LDA D
        CLC
        ADC #32
        STA D
        BCC gr1
        INC D+1
gr1:    INY
        CPY #12
        BNE gr
        PLA
        STA D+1
        PLA
        STA D
        INC D                   ; next column (never crosses a page: rows are 32-byte aligned)
        INC Q
        BNE ch1
        INC Q+1
ch1:    DEC T
        BRA chr
cdone:
        ; the eight columns
        STZ col
cl:     LDA col
        CLC
        ADC #6
        TAY
        LDA (P),Y               ; block index of this column
        ASL A
        ASL A
        TAX                     ; X = block*4 (offset in the block table)
        LDA col                 ; SAT entry: y=256 (screen 192), x=32+32*col, pattern, attr $118F
        ASL A
        ASL A
        ASL A
        TAY                     ; Y = col*8
        LDA #$00
        STA satt,Y
        LDA #$01
        STA satt+1,Y
        LDA col
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        CLC
        ADC #32
        STA satt+2,Y
        LDA #0
        ADC #0
        STA satt+3,Y
        LDA SD+8,X
        STA satt+4,Y
        LDA SD+9,X
        STA satt+5,Y
        LDA #$8F
        STA satt+6,Y
        LDA #$11
        STA satt+7,Y
        CPX #0
        BEQ cn                  ; black column: nothing to draw
        LDA SD+6,X
        STA G                   ; G = VRAM address of the block
        LDA SD+7,X
        STA G+1
        JSR upcol
cn:     INC col
        LDA col
        CMP #8
        BNE cl
        RTS

; upload bitmap column col (32x32) to the 4 cells at VRAM G
upcol:  STZ T                   ; cell 0..3
uc1:    LDA T                   ; MAWR = G + T*64
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        CLC
        ADC G
        PHA
        LDA G+1
        ADC #0
        TAX
        PLA
        JSR mawr
        LDA T                   ; D = BM + (T>>1)*16*32 + col*4 + (T&1)*2
        AND #2                  ; 0 or 2 = +$000 / +$200
        CLC
        ADC #>BM
        STA D+1
        LDA col
        ASL A
        ASL A
        STA D
        LDA T
        AND #1
        ASL A
        ADC D
        STA D
        LDA D                   ; plane 0: background (inverted text)
        PHA
        LDX #16
p0:     LDY #1
        LDA (D),Y
        EOR #$FF
        STA $0002
        LDA (D)
        EOR #$FF
        STA $0003
        JSR dnext
        DEX
        BNE p0
        PLA
        STA D
        LDA D+1
        SEC
        SBC #2
        STA D+1
        LDX #16                 ; plane 1: text
p1:     LDY #1
        LDA (D),Y
        STA $0002
        LDA (D)
        STA $0003
        JSR dnext
        DEX
        BNE p1
        LDX #32                 ; planes 2 and 3
p2:     STZ $0002
        STZ $0003
        DEX
        BNE p2
        INC T
        LDA T
        CMP #4
        BNE uc1
        RTS

dnext:  LDA D                   ; D += 32
        CLC
        ADC #32
        STA D
        BCC dx
        INC D+1
dx:     RTS

; ---------------------------------------------------------------- data (filled by the build)
dir:                            ; directory: count, then per scene key lo, key hi, sector mid, lo, count (appended by tools/subs.py)
