#!/usr/bin/env python3
"""Show the local time on the FT-7900 head unit.

    head_clock.py [--device /dev/hidrawN] [--backlight 0-7]

Needs the head on the stm32-radio-head-usb adapter (HID head link, report 2).

Big digits: " HH.MM " with the decimal point flashing every second.
Channel digits: seconds. S-meter: fills across each minute.

The frame is sent when it changes and resent every 0.5 s (the adapter shows
dashes after 1.5 s without one). Ctrl+C or SIGTERM sends the length-0 release
report, which shows the dashes at once.
"""

import argparse
import glob
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ft9700  # noqa: E402

VID_PID = "00001209:00000002"
REPORT_ID = 2
CHUNK_MAX = 62          # report 2: length byte + up to 62 data bytes
RESEND_S = 0.5

INV14 = {v: k for k, v in ft9700.MAP["font14"].items()}
INV7 = {v: k for k, v in ft9700.MAP["font7"].items()}


def find_device():
    """The adapter's hidraw node: our VID:PID with report 2 in its descriptor."""
    for node in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(os.path.join(node, "device/uevent")) as f:
                uevent = f.read()
            with open(os.path.join(node, "device/report_descriptor"), "rb") as f:
                rdesc = f.read()
        except OSError:
            continue
        if f"HID_ID=0003:{VID_PID}" in uevent.upper() and \
                bytes([0x85, REPORT_ID]) in rdesc:
            return "/dev/" + os.path.basename(node)
    return None


def send(fd, frame):
    os.write(fd, bytes([REPORT_ID, len(frame)]) + frame +
             bytes(CHUNK_MAX - len(frame)))


def frame(big, chan, dp, meter, backlight):
    """A display frame: 6 big characters, 3 channel digits (left to right)."""
    fr = bytearray(ft9700.DISPLAY_FRAME_LEN)
    fr[0] = 0x80

    def setb(i):
        fr[i // 8] |= 1 << (i % 8)

    for d, ch in enumerate(big):
        for j, b in enumerate(ft9700.MAP["freq"][d]):
            if b != ft9700.UNUSED and INV14[ch] >> j & 1:
                setb(b)
    for d, ch in enumerate(chan):
        for j, b in enumerate(ft9700.MAP["chan"][d]):
            if INV7[ch] >> j & 1:
                setb(b)
    if dp:
        setb(ft9700.FREQ_DP[2])
    for b in ft9700.MAP["smeter"][:meter]:
        setb(b)
    for k, b in enumerate(ft9700.MAP["backlight"]):
        if backlight >> k & 1:
            setb(b)
    return bytes(fr)


def clock_frame(now, backlight):
    t = time.localtime(now)
    return frame(f" {t.tm_hour:02d}{t.tm_min:02d} ", f" {t.tm_sec:02d}",
                 dp=(now % 1) < 0.5,
                 meter=t.tm_sec * len(ft9700.MAP["smeter"]) // 59,
                 backlight=backlight)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--device", help="hidraw node (default: find it)")
    ap.add_argument("--backlight", type=int, default=5, choices=range(8))
    args = ap.parse_args()

    dev = args.device or find_device()
    if not dev:
        sys.exit("no head-link adapter found")
    fd = os.open(dev, os.O_RDWR)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    last, next_resend = None, 0.0
    try:
        while True:
            fr = clock_frame(time.time(), args.backlight)
            if fr != last or time.monotonic() >= next_resend:
                send(fd, fr)
                last, next_resend = fr, time.monotonic() + RESEND_S
            time.sleep(0.05)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        send(fd, b"")       # release: dashes at once


if __name__ == "__main__":
    main()
