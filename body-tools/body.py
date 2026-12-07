#!/usr/bin/env python3
"""Stand in for the FT-7900 head on a serial port wired to the radio body.

    body.py serve /dev/ttyUSB0          # run the fake head (keep it running)
    body.py serve IL0 --display IL1     # same, through the interloper
    body.py show                        # current display
    body.py press BAND_SET [--hold MS]  # press a learnt key, print the changes
    body.py dial N                      # turn the DIAL N clicks (+ cw, - ccw)
    body.py frame HEX --hold MS         # send a raw keypad frame (experiments)
    body.py watch                       # print display changes as they come
    body.py learn --hid KEY...          # learn key codes from the real head

`serve` sends a keypad frame every 10 ms (as the head does) and decodes the
body's display frames; every display change goes to body.log. The other
commands talk to it over a unix socket, so the body never sees the head go
away between commands.

Safety: byte 2 (PTT) is forced to the released level in every frame sent;
keys listed in BLOCKED are refused.
"""

import argparse
import json
import os
import select
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ft9700  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS_FILE = os.path.join(HERE, "keys.json")
SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ft7900-body.sock")
LOG = os.path.join(HERE, "body.log")

FRAME_PERIOD = 0.010
PTT_RELEASED = 0x7F
SETTLE_S = 0.6          # display unchanged this long = settled
SETTLE_MAX_S = 4.0
BLOCKED = {"MIC_PTT", "PTT"}


def load_keys():
    if not os.path.exists(KEYS_FILE):
        return {}
    with open(KEYS_FILE) as f:
        return json.load(f)


def key_frame(changes):
    """Idle frame with {byte: value} applied; PTT always released."""
    fr = bytearray(ft9700.IDLE_KEYS)
    for b, v in changes.items():
        fr[int(b)] = int(v) & 0x7F
    fr[ft9700.PTT_BYTE] = PTT_RELEASED
    fr[0] = ft9700.KEY_SYNC
    return bytes(fr)


# ------------------------------------------------------------------ server

class FakeHead:
    def __init__(self, port, baud, display_port=None):
        import serial
        if display_port:
            # Interloper: take over head->body (RTS dropped) to send keys,
            # monitor body->head for the display (it still reaches the head).
            self.ser = serial.Serial()
            self.ser.port, self.ser.baudrate, self.ser.timeout = port, baud, 0
            self.ser.rts = False
            self.ser.open()
            self.ser_rx = serial.Serial(display_port, baud, timeout=0)
        else:
            self.ser = serial.Serial(port, baud, timeout=0)
            self.ser_rx = self.ser
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.tx = ft9700.IDLE_KEYS
        self.display = None
        self.changes = []          # (t, Display) for every visible change
        self.frames = 0
        self.rx = ft9700.Reassembler(ft9700.DISPLAY_FRAME_LEN)
        self.other = bytearray()
        self.log = open(LOG, "a", buffering=1)
        self.log.write(f"# serve {port} {display_port or ''} "
                       f"{time.strftime('%F %T')}\n")
        self.running = True

    def run(self):
        next_tx = time.monotonic()
        while self.running:
            now = time.monotonic()
            if now >= next_tx:
                with self.lock:
                    tx = self.tx
                self.ser.write(tx)
                next_tx += FRAME_PERIOD
                if next_tx < now:
                    next_tx = now + FRAME_PERIOD
            try:
                data = self.ser_rx.read(256)
                if self.ser_rx is not self.ser:
                    self.ser.read(256)      # the real head's keys: not used
            except Exception as e:      # port gone: stop the whole server
                print(f"serial port lost: {e}", file=sys.stderr, flush=True)
                self.log.write(f"# serial port lost: {e}\n")
                if os.path.exists(SOCK):
                    os.unlink(SOCK)
                os._exit(1)
            if data:
                self._rx(data)
            else:
                time.sleep(0.001)

    def _rx(self, data):
        for fr in self.rx.feed(data):
            d = ft9700.Display(fr)
            with self.cond:
                self.frames += 1
                if self.display is None or d.key() != self.display.key():
                    t = time.monotonic()
                    self.changes.append((t, d))
                    self.log.write(f"{time.strftime('%T')} {d}  {fr.hex()}\n")
                    self.cond.notify_all()
                self.display = d

    def set_tx(self, frame):
        with self.lock:
            self.tx = frame
        self.log.write(f"{time.strftime('%T')} >> {frame.hex(' ')}\n")

    def settle(self, since):
        """Wait until the display has been still for SETTLE_S."""
        end = time.monotonic() + SETTLE_MAX_S
        with self.cond:
            while time.monotonic() < end:
                last = self.changes[-1][0] if self.changes else 0
                quiet = time.monotonic() - max(last, since)
                if quiet >= SETTLE_S:
                    break
                self.cond.wait(SETTLE_S - quiet)
            return [str(d) for t, d in self.changes if t >= since]

    def hold(self, frame, hold_s):
        start = time.monotonic()
        self.set_tx(frame)
        time.sleep(hold_s)
        self.set_tx(ft9700.IDLE_KEYS)
        return self.settle(start)


def serve(args):
    head = FakeHead(args.port, args.baud, args.display)
    threading.Thread(target=head.run, daemon=True).start()
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK)
    srv.listen(1)
    print(f"fake head on {args.port}; socket {SOCK}; log {LOG}", flush=True)
    try:
        while True:
            conn, _ = srv.accept()
            with conn:
                req = json.loads(conn.makefile().readline())
                try:
                    resp = handle(head, req)
                except Exception as e:      # report, keep serving
                    resp = {"error": repr(e)}
                conn.sendall((json.dumps(resp) + "\n").encode())
    except KeyboardInterrupt:
        pass
    finally:
        head.set_tx(ft9700.IDLE_KEYS)
        time.sleep(0.05)
        head.running = False
        os.unlink(SOCK)


def handle(head, req):
    cmd = req["cmd"]
    keys = load_keys()
    if cmd == "show":
        d = head.display
        return {"display": str(d) if d else None,
                "raw": d.raw.hex() if d else None, "frames": head.frames,
                "bad": head.rx.bad}
    if cmd == "press":
        name = req["key"]
        if name in BLOCKED or "PTT" in name:
            return {"error": f"{name} is blocked"}
        if name not in keys:
            return {"error": f"unknown key {name}; known: {sorted(keys)}"}
        return {"changes": head.hold(key_frame(keys[name]), req["hold"] / 1000)}
    if cmd == "frame":
        fr = key_frame(dict(enumerate(bytes.fromhex(req["hex"]))))
        return {"sent": fr.hex(" "),
                "changes": head.hold(fr, req["hold"] / 1000)}
    if cmd == "dial":
        knob = keys.get("_DIAL")
        if not knob:
            return {"error": "DIAL not learnt"}
        seq = knob["cw" if req["n"] > 0 else "ccw"]
        start = time.monotonic()
        for _ in range(abs(req["n"])):
            for v in seq:
                head.set_tx(key_frame({1: v}))
                time.sleep(knob.get("step_s", 0.03))
        head.set_tx(key_frame({1: seq[-1]}))
        return {"changes": head.settle(start)}
    if cmd == "since":
        with head.cond:
            return {"changes": [str(d) for t, d in head.changes
                                if t >= req["t"]]}
    return {"error": f"bad command {cmd}"}


# ------------------------------------------------------------------ client

def call(req):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(SOCK)
    except OSError:
        sys.exit(f"no server on {SOCK}: run `body.py serve PORT` first")
    s.sendall((json.dumps(req) + "\n").encode())
    resp = json.loads(s.makefile().readline())
    if "error" in resp:
        sys.exit(resp["error"])
    return resp


def print_changes(resp):
    for line in resp.get("changes", []):
        print("  ", line)
    if not resp.get("changes"):
        print("   (no display change)")


def watch(_args):
    with open(LOG) as f:
        f.seek(0, 2)
        while True:
            line = f.readline()
            if line:
                print(line.rstrip())
            else:
                time.sleep(0.05)


# ------------------------------------------------------------------- learn

FRONT_KEYS = ["MHZ_PRI", "TONE_HM_RV", "LOW_ACC", "BAND_SET", "VM_MW",
              "SCAN_SEL", "SSCH_ARTS", "HM_1", "HM_2", "HM_3", "HM_4",
              "HM_5", "HM_6"]
MIC_KEYS = ["MIC_P1", "MIC_P2", "MIC_P3", "MIC_P4", "MIC_UP", "MIC_DWN"] + \
    [f"MIC_{c}" for c in "1234567890*#ABCD"]


def key_source(args):
    """Yields 13-byte keypad frames from the real head."""
    rx = ft9700.Reassembler(ft9700.KEY_FRAME_LEN)
    if args.hid:
        sys.path.insert(0, os.path.expanduser("~/stm32-radio-head/tools"))
        from head_display import find_device, REPORT_ID, CHUNK_MAX
        dev = find_device()
        if not dev:
            sys.exit("no head-link adapter found")
        fd = os.open(dev, os.O_RDWR)

        def read():
            if select.select([fd], [], [], 0.05)[0]:
                rep = os.read(fd, 64)
                if rep and rep[0] == REPORT_ID and rep[1] <= CHUNK_MAX:
                    return rep[2:2 + rep[1]]
            return b""
    else:
        import serial
        ser = serial.Serial(args.serial, 19200, timeout=0.05)
        read = ser.read
    while True:
        for fr in rx.feed(read()):
            yield fr


def learn(args):
    """Record the head while the user presses keys in a given order, then
    split the recording into presses and name them in that order."""
    keys = load_keys()
    names = args.keys or (FRONT_KEYS + MIC_KEYS)
    src = key_source(args)
    print(f"Recording for {args.seconds:.0f} s. Press each key once, about "
          "1/2 s, with a gap of 1 s, in this order:")
    print("  " + " ".join(names))
    print("Turn the DIAL, if asked, slowly one click at a time.", flush=True)
    frames = collect(src, args.seconds)
    with open(os.path.join(HERE, "learn.log"), "a") as f:
        f.write(f"# {time.strftime('%F %T')} {' '.join(names)}\n")
        for t, fr in frames:
            f.write(f"{t:.3f} {fr.hex()}\n")
    idle = [fr for _, fr in frames]
    common = bytes(max(set(c), key=c.count) for c in zip(*idle))
    print("idle frame:", common.hex(" "))

    # A press = a run of frames whose key bytes differ from idle.
    key_bytes = [i for i in range(3, ft9700.KEY_FRAME_LEN) if i not in (6, 7)]
    presses, cur = [], None
    for t, fr in frames:
        diff = {str(i): fr[i] for i in key_bytes if fr[i] != common[i]}
        if diff:
            if cur is None:
                cur = {"t": t, "frames": []}
            cur["frames"].append(diff)
            cur["end"] = t
        elif cur is not None:
            presses.append(cur)
            cur = None
    dial = []
    for (t0, a), (t1, b) in zip(frames, frames[1:]):
        if a[1] != b[1]:
            dial.append((t1, a[1], b[1]))

    print(f"{len(presses)} press(es), {len(dial)} dial change(s)")
    for i, p in enumerate(presses):
        # the most common non-idle state while held
        states = [json.dumps(d, sort_keys=True) for d in p["frames"]]
        state = json.loads(max(set(states), key=states.count))
        name = names[i] if i < len(names) else f"EXTRA_{i}"
        print(f"  {name:12s} {p['end'] - p['t'] + 0.01:4.2f} s  {state}")
        if i < len(names):
            keys[name] = state
    if len(presses) != len(names):
        print("COUNT MISMATCH: keys.json not updated; see learn.log")
        return
    for t, a, b in dial:
        print(f"  dial {t - frames[0][0]:6.2f} s: {a:#04x} -> {b:#04x}")
    save_keys(keys)
    print(f"saved {KEYS_FILE}")


def collect(src, seconds):
    end = time.monotonic() + seconds
    out = []
    while time.monotonic() < end:
        out.append((time.monotonic(), next(src)))
    return out


def save_keys(keys):
    with open(KEYS_FILE, "w") as f:
        json.dump(keys, f, indent=1, sort_keys=True)


# -------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("serve")
    p.add_argument("port", help="serial port to the body, or the "
                   "interloper's head-to-body port")
    p.add_argument("--display", help="interloper's body-to-head port: "
                   "monitor the display there, send keys on PORT")
    p.add_argument("--baud", type=int, default=19200)
    sub.add_parser("show")
    sub.add_parser("watch")
    p = sub.add_parser("press")
    p.add_argument("key")
    p.add_argument("--hold", type=int, default=150, help="ms (default 150)")
    p = sub.add_parser("dial")
    p.add_argument("n", type=int)
    p = sub.add_parser("frame")
    p.add_argument("hex")
    p.add_argument("--hold", type=int, default=150)
    p = sub.add_parser("learn")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--hid", action="store_true",
                   help="head on the stm32-radio-head adapter")
    g.add_argument("--serial", help="head on a serial port")
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("keys", nargs="*", help="key names in press order "
                   "(default: all front and mic keys)")
    args = ap.parse_args()

    if args.cmd == "serve":
        serve(args)
    elif args.cmd == "watch":
        watch(args)
    elif args.cmd == "learn":
        learn(args)
    elif args.cmd == "show":
        r = call({"cmd": "show"})
        print(r["display"], f"({r['frames']} frames, {r['bad']} bad)")
        print("raw", r["raw"])
    elif args.cmd == "press":
        print_changes(call({"cmd": "press", "key": args.key, "hold": args.hold}))
    elif args.cmd == "dial":
        print_changes(call({"cmd": "dial", "n": args.n}))
    elif args.cmd == "frame":
        r = call({"cmd": "frame", "hex": args.hex, "hold": args.hold})
        print("sent", r["sent"])
        print_changes(r)


if __name__ == "__main__":
    main()
