# FT-7900R manual notes (for the body explorer)

Source: Yaesu FT-7900R Operating Manual, Set (Menu) mode chapter, printed pp. 65-80
(https://www.manualslib.com/manual/381770/Yaesu-Ft-7900r.html, pages 67-82).
Paraphrased; menu names as printed. To be confirmed against what the body shows.

## Set (menu) mode
- Enter: hold BAND(SET) 1/2 s. Select item: DIAL. Edit: press BAND(SET) briefly,
  then DIAL changes the value. Save: press BAND(SET) briefly. Exit: hold BAND(SET) 1/2 s.
- "HYP" upper left: item stored per Hyper memory. "E CH": per mode (VFO/Memory/Home).

| # | Name | Function | Values (default first where known) |
|---|------|----------|------------------------------------|
| 1 | APO | auto power off | OFF, 0.5-12.0 H |
| 2 | AR BEP | ARTS beep | INRANG, ALWAYS, OFF |
| 3 | AR INT | ARTS poll interval | 25sec, 15sec |
| 4 | ARS | auto repeater shift | ARS.ON/ARS.OFF (band) |
| 5 | BEEP | beeper | KEY+SC, KEY, OFF |
| 6 | CLK.SFT | CPU clock shift | SFT.OFF, SFT.ON |
| 7 | CWID | CW ID in ARTS | TX OFF, TX ON |
| 8 | CW WRT | write CW ID callsign | (write action - do not edit) |
| 9 | DCS.COD | DCS code | DCS.023 ... (104) |
| 10 | DCS.N/R | DCS polarity | T/RX N, RX R, TX R, T/RX R |
| 11 | DIMMER | brightness | DIM 1, DIM 2, DIM 3, DIM.OFF |
| 12 | DT DLY | DTMF delay | 450MS, 50..1000MS |
| 13 | DT SPD | DTMF speed | 50MS, 75MS, 100MS |
| 14 | DT WRT | write DTMF memories | (write action - do not edit) |
| 15 | EDG.BEP | band edge beep | BEP.OFF, BEP.ON |
| 16 | HM/REV | TONE(HM/RV) alt / V/M cycle | REV, HOME |
| 17 | HYPER | hyper memory auto write | 1-AUTO, MANUAL, AUTO |
| 18 | I NET | internet mode | INT.COD, INT.MEM |
| 19 | INT CD | WIRES code | CODE 1, 0-9 A-F |
| 20 | INT MR | internet link code | d-1 .. d-16 |
| 21 | LOCK | lock combination | LK ALL, LK KEY, LK DIAL, LK K+D, LK PTT, LK P+K, LK P+D |
| 22 | MIC | mic type | MH-48, MH-42 |
| 23 | NAME | show freq or tag | FREQ, ALPHA |
| 24 | NM WRT | write alpha tags | (write action - do not edit) |
| 25 | PKT.MIC | mic in packet | MIC.OFF, MIC.ON |
| 26 | PKT.SPD | packet rate | 1200bps, 9600bps |
| 27 | PRG.PNL | LOW(ACC) hold function | WX, REV, RPTR, SQ.OF, LOCK, DIM |
| 28 | PRG P1 | mic P1(ACC) | BAND (list below) |
| 29 | PRG P2 | mic P2(P) | V/M |
| 30 | PRG P3 | mic P3(P1) | TONE |
| 31 | PRG P4 | mic P4(P2) | LOW |
| 32 | RF SQL | RF squelch | OFF, S-2..S-9, S-FULL |
| 33 | RPT.MOD | repeater shift | RPT.OFF, RPT.-, RPT.+ (band) |
| 34 | PRI.RVT | priority revert | RVT.OFF, RVT.ON |
| 35 | RX MOD | receive mode | AUTO, FM, AM |
| 36 | S SRCH | smart search | SINGLE, CONT |
| 37 | SCAN | scan resume | BUSY, TIME, HOLD |
| 38 | SCN MD | memory scan select | MEM, ONLY |
| 39 | SHIFT | repeater offset | 0.00-99.95 MHz (band) |
| 40 | SKIP | flagged memories | OFF, SKIP, ONLY |
| 41 | SPLIT | split tone | SPL.OFF, SPL.ON |
| 42 | SQL.TYP | tone squelch | OFF, ENC, ENCDEC, REV TN, DCS |
| 43 | STEP | tuning step | AUTO, 5.0k ... 100k (band) |
| 44 | TN FRQ | CTCSS tone | 100 Hz; 67.0-254.1 |
| 45 | TOT | time-out timer | 6 min; 1-30, OFF |
| 46 | VFO.BND | VFO band wrap | BND.ON, BND.OFF |
| 47 | WID.NAR | deviation | WIDE, NARROW |
| 48 | WX ALT | weather alert | ALT.OFF, ALT.ON |

Mic P-key choices: SQ.OF TCAL SSCH ARTS TN.FQ DCSC WX RPTR PRI LOW TONE MHz REV HOME BAND V/M SCAN.

## Front panel (partial)
- Hold any key 1/2 s for its bracketed function (e.g. BAND -> SET, V/M -> MW, LOW -> ACC/PRG.PNL).
- TONE(HM/RV) hold: reverse (REV) or Home (HOME), per menu 16. V/M: VFO / Memory / Home.
- Hyper memory keys: brief press recalls, hold 2 s stores the whole radio setup.
- QUICK LOCK: hold 1/2 s.

## Never do from the explorer
- Power-on with MHz(PRI) held: reset menu (F-1 SETRST ... F-5 ALLRST, F-7 CLONE).
- PTT, or anything that transmits (ARTS, DTMF send, WIRES access, TCAL).
- Edit the write-action items (CW WRT, DT WRT, NM WRT).
- Hyper memory key held 2 s (overwrites a hyper memory).
