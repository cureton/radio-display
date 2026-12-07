"""FT-9700 head <-> body link: display frame decoding and keypad frames.

The radio body sends 42-byte display frames (first byte has bit 7 set, the
rest are 7-bit) and the head answers with 13-byte keypad frames starting
0x80, about 100 per second. Both run at 19200 8N1.

The display bit map and the fonts are read from display-state/DisplayState.h
and FontMap.h, so this module and the C++ library share one source of truth.
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(HERE, "..", "display-state")

DISPLAY_FRAME_LEN = 42
KEY_FRAME_LEN = 13
KEY_SYNC = 0x80

# Keypad frame with nothing pressed, as captured from the head.
IDLE_KEYS = bytes.fromhex("80 00 7f 00 7f 7f 21 00 7f 7f 7f 08 00")
PTT_BYTE = 2


# ---------------------------------------------------------------- parsing

def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _parse_bitmap(text):
    body = re.search(r"enum class DisplayBitMap[^{]*\{(.*?)\};", text, re.S).group(1)
    bits, value = {}, -1
    for entry in body.split(","):
        entry = entry.strip()
        if not entry:
            continue
        if "=" in entry:
            name, expr = (s.strip() for s in entry.split("=", 1))
            value = 0xFFFF if expr == "UINT16_MAX" else int(expr, 0)
        else:
            name, value = entry, value + 1
        bits[name] = value
    return bits


def _parse_array(text, name):
    m = re.search(r"\b%s\b[^=]*=\s*\{(.*?)\};" % name, text, re.S)
    return re.findall(r"DisplayBitMap::(\w+)", m.group(1))


def _parse_font(text, name, mask):
    m = re.search(r"\b%s\b[^=]*=\s*\{\{(.*?)\}\};" % name, text, re.S)
    font = {}
    for ch, pat in re.findall(r"\{'(.)',\s*0b([01]+)\}", m.group(1)):
        font.setdefault(int(pat, 2) & mask, ch)    # first character wins
    return font


def _load():
    with open(os.path.join(STATE_DIR, "DisplayState.h")) as f:
        state = _strip_comments(f.read())
    with open(os.path.join(STATE_DIR, "FontMap.h")) as f:
        fonts = _strip_comments(f.read())
    bits = _parse_bitmap(state)

    def idx(names):
        return [bits[n] for n in names]

    freq = idx(_parse_array(state, "OPERATING_FREQUENCY_DIGITS"))
    chan = idx(_parse_array(state, "MEMORY_CHANNEL_DIGITS"))
    return {
        "bits": bits,
        "freq": [freq[i:i + 15] for i in range(0, len(freq), 15)],
        "chan": [chan[i:i + 7] for i in range(0, len(chan), 7)],
        "smeter": idx(_parse_array(state, "S_AND_PO_LEVEL")),
        "backlight": idx(_parse_array(state, "BACKLIGHT_LEVEL_BITS")),
        "annunciators": _parse_array(state, "ANNUNCIATOR_BITS"),
        "unknown": _parse_array(state, "UNKNOWN_BITS"),
        "font14": _parse_font(fonts, "FOURTEEN_SEGMENT_FONT_MAP", 0x3FFF),
        "font7": _parse_font(fonts, "EIGHT_SEGMENT_FONT_MAP", 0x7F),
    }


MAP = _load()
UNUSED = 0xFFFF
FREQ_DP = {2: MAP["bits"]["OPERATING_FREQ_DIGIT_3_SEG_DP"],
           5: MAP["bits"]["OPERATING_FREQ_DIGIT_6_SEG_DP"]}

# Glyphs learnt from the radio itself (pattern -> character) take priority
# over FontMap.h, whose letters are unverified. Filled by glyphs.json.
GLYPHS_FILE = os.path.join(HERE, "glyphs.json")
LEARNT_GLYPHS = {}
if os.path.exists(GLYPHS_FILE):
    import json
    with open(GLYPHS_FILE) as f:
        LEARNT_GLYPHS = {int(k, 16): v for k, v in json.load(f).items()}


# --------------------------------------------------------------- decoding

def _bit(frame, i):
    return (frame[i // 8] >> (i % 8)) & 1


def _pattern(frame, seg_bits):
    p = 0
    for j, b in enumerate(seg_bits):
        if b != UNUSED and _bit(frame, b):
            p |= 1 << j
    return p


def _glyph14(p):
    if p in LEARNT_GLYPHS:
        return LEARNT_GLYPHS[p]
    return MAP["font14"].get(p)


class Display:
    """A decoded display frame."""

    def __init__(self, frame):
        if len(frame) != DISPLAY_FRAME_LEN:
            raise ValueError("display frame must be 42 bytes")
        self.raw = bytes(frame)
        self.freq_patterns = [_pattern(frame, d) for d in MAP["freq"]]
        self.chan_patterns = [_pattern(frame, d) for d in MAP["chan"]]

        text = ""
        self.unknown_glyphs = []
        for i, p in enumerate(self.freq_patterns):
            ch = _glyph14(p)
            if ch is None:
                ch = "?"
                self.unknown_glyphs.append((i, p))
            text += ch
            if i in FREQ_DP and _bit(frame, FREQ_DP[i]):
                text += "."
        self.freq = text
        # MEMORY_CHANNEL_DIGITS runs left to right; the first digit stands
        # apart on the LCD ("8 88").
        d = [MAP["font7"].get(p, "?") for p in self.chan_patterns]
        self.chan = f"{d[0]} {d[1]}{d[2]}"

        b = MAP["bits"]
        self.flags = sorted(
            n.replace("ANNUNCIATOR_", "") for n in MAP["annunciators"]
            if "_SEG_DP" not in n and _bit(frame, b[n]))
        self.smeter = sum(_bit(frame, i) for i in MAP["smeter"])
        self.backlight = sum(_bit(frame, i) << k
                             for k, i in enumerate(MAP["backlight"]))
        self.unknown_bits = [n for n in MAP["unknown"] if _bit(frame, b[n])]

    def key(self):
        """What a person reading the LCD would see (no meter, no backlight)."""
        return (self.freq, self.chan, tuple(self.flags), tuple(self.unknown_bits))

    def __str__(self):
        s = f"[{self.freq:>8}] ch[{self.chan}]"
        if self.flags:
            s += " " + " ".join(self.flags)
        if self.smeter:
            s += f" S{self.smeter}"
        s += f" bl{self.backlight}"
        if self.unknown_bits:
            s += " ?" + ",".join(self.unknown_bits)
        if self.unknown_glyphs:
            s += " glyphs:" + ",".join(f"{i}={p:04x}" for i, p in self.unknown_glyphs)
        return s


# ------------------------------------------------------------- framing

class Reassembler:
    """Splits a byte stream into frames that start with a bit-7 byte."""

    def __init__(self, length):
        self.length = length
        self.buf = bytearray()
        self.bad = 0

    def feed(self, data):
        frames = []
        for byte in data:
            if byte & 0x80:
                if self.buf:
                    self.bad += 1       # short frame
                self.buf = bytearray([byte])
            elif self.buf:
                self.buf.append(byte)
                if len(self.buf) == self.length:
                    frames.append(bytes(self.buf))
                    self.buf = bytearray()
        return frames
