"""Hush A/B listening test for Bose QC Ultra Headphones (2nd Gen).

THIS SCRIPT SWITCHES SETTINGS BACK AND FORTH, THEN PUTS THEM BACK.

Switching back and forth is much easier to hear than one change. Each
section flips a setting every 4 seconds, 3 times, and prints what is on
right now, so you know what to listen for.

Sections:
  A. EQ: FLAT (0/0/0)  <->  BASS HEAVY (Bass +10, Mid 0, Treble -10)
  B. In Quiet mode: noise cancelling OFF  <->  ON   (the most obvious one)
  C. In Quiet mode: noise level 0 (most cancelling)  <->  10 (least)
  D. In Aware mode: noise level 0 (most cancelling)  <->  10 (least)
  E. In Quiet mode: spatial audio OFF  <->  ON (head tracking)

After each section it asks what you heard. At the end it restores your
original mode, live settings and EQ, and checks them. Ctrl+C stops early
and still restores.

Usage (Windows PowerShell, not WSL), with music playing and some
background noise nearby:
    python ab_test.py E458BCC12D4A

Protocol facts (channel 2, [31.3] mode, [31.10] live audio settings,
[1.7] EQ) are from bosectl by Aaron Bockelie
(https://github.com/aaronsb/bosectl), MIT License,
Copyright (c) Aaron Bockelie. No bosectl code is copied.
"""

import argparse
import re
import socket
import sys
import time

OP_GET, OP_SETGET, OP_ERROR, OP_START = 1, 2, 4, 5
MODE_NAMES = {0: "Quiet", 1: "Aware", 2: "Immersion", 3: "Cinema"}
MODE, LIVE, EQ = (31, 3), (31, 10), (1, 7)
HOLD, CYCLES = 4.0, 3


class Link:
    def __init__(self, mac, channel):
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        self.sock.settimeout(8.0)
        self.sock.connect((mac, channel))
        time.sleep(0.5)
        self._read(0.3)

    def _read(self, wait):
        data = b""
        self.sock.settimeout(wait)
        try:
            while True:
                more = self.sock.recv(4096)
                if not more:
                    break
                data += more
        except (socket.timeout, BlockingIOError):
            pass
        return data

    def ask(self, addr, op, payload=b""):
        self._read(0.05)
        fb, fn = addr
        self.sock.send(bytes([fb, fn, op & 0x0F, len(payload)]) + payload)
        time.sleep(0.25)
        self.sock.settimeout(3.0)
        try:
            data = self.sock.recv(4096)
        except socket.timeout:
            return None
        data += self._read(0.4)
        pos = 0
        while pos + 4 <= len(data):
            rfb, rfn, rop, ln = data[pos], data[pos + 1], data[pos + 2] & 0x0F, data[pos + 3]
            if (rfb, rfn) == addr:
                return rop, data[pos + 4:pos + 4 + ln], data
            pos += 4 + ln
        return None

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def read_mode(link):
    r = link.ask(MODE, OP_GET)
    return r[1][0] if r and r[0] != OP_ERROR and r[1] else None


def read_live(link):
    r = link.ask(LIVE, OP_GET)
    return list(r[1][:5]) if r and r[0] != OP_ERROR and len(r[1]) >= 5 else None


def read_eq(link):
    r = link.ask(EQ, OP_GET)
    if not r or r[0] == OP_ERROR:
        return None
    body, bands = r[1], {}
    for i in range(0, len(body) - 3, 4):
        cur = body[i + 2]
        bands[body[i + 3]] = cur - 256 if cur > 127 else cur
    return bands


def set_eq(link, bass, mid, treble):
    for band, val in ((0, bass), (1, mid), (2, treble)):
        link.ask(EQ, OP_SETGET, bytes([val & 0xFF, band]))


def set_live(link, level, spatial, wind, anc):
    return link.ask(LIVE, OP_SETGET, bytes([level, 0, spatial, wind, anc]))


def flip(label_a, do_a, label_b, do_b):
    for i in range(CYCLES):
        for label, action in ((label_a, do_a), (label_b, do_b)):
            action()
            print("   NOW: %-28s (%d of %d)" % (label, i + 1, CYCLES))
            time.sleep(HOLD)


def ask_heard(section, notes):
    heard = input("  What did you hear when it switched? (a few words, then Enter): ").strip()
    notes.append((section, heard or "(nothing typed)"))


def main():
    ap = argparse.ArgumentParser(description="A/B listening test (changes and restores settings).")
    ap.add_argument("mac", help="Bluetooth address, e.g. E458BCC12D4A")
    ap.add_argument("--channel", type=int, default=2)
    args = ap.parse_args()

    mac = args.mac.strip().upper().replace("-", ":")
    if re.fullmatch(r"[0-9A-F]{12}", mac):
        mac = ":".join(mac[i:i + 2] for i in range(0, 12, 2))
    if not re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", mac):
        sys.exit("That doesn't look like a Bluetooth address.")
    if not hasattr(socket, "AF_BLUETOOTH"):
        sys.exit("This Python has no Bluetooth support. Use Windows Python in PowerShell, not WSL.")

    print("Hush A/B listening test. Connecting to %s ..." % mac)
    try:
        link = Link(mac, args.channel)
    except OSError as e:
        sys.exit("Could not connect (%s). Headphones on? Bose app on phone closed?" % e)

    o_mode, o_live, o_eq = read_mode(link), read_live(link), read_eq(link)
    print("\nYour current settings:")
    print("  Mode: %s" % MODE_NAMES.get(o_mode, o_mode))
    print("  Live: %s" % o_live)
    print("  EQ:   %s" % o_eq)
    if o_mode is None or not o_live or not o_eq or len(o_eq) < 3:
        link.close()
        sys.exit("\nCould not read all current settings, so nothing was changed.")

    print("\nHeadphones on, music playing, some background noise nearby.")
    print("Each section switches every %d seconds, %d times." % (HOLD, CYCLES))
    if input("Type yes to start: ").strip().lower() not in ("yes", "y", "ja", "j"):
        link.close()
        sys.exit("Cancelled. Nothing was changed.")

    notes = []
    try:
        print("\n[A] EQ: listen to the bass and the brightness of the music")
        flip("FLAT (0 / 0 / 0)", lambda: set_eq(link, 0, 0, 0),
             "BASS HEAVY (+10 / 0 / -10)", lambda: set_eq(link, 10, 0, -10))
        set_eq(link, o_eq[0], o_eq[1], o_eq[2])
        ask_heard("A EQ flat <-> bass heavy", notes)

        print("\n[B] Switching to Quiet mode, then noise cancelling OFF <-> ON")
        link.ask(MODE, OP_START, bytes([0, 0]))
        time.sleep(1.5)
        flip("NOISE CANCELLING OFF", lambda: set_live(link, 0, 0, 0, 0),
             "NOISE CANCELLING ON", lambda: set_live(link, 0, 0, 0, 1))
        ask_heard("B Quiet: ANC off <-> on", notes)

        print("\n[C] Still in Quiet: noise level MOST <-> LEAST cancelling")
        flip("MOST cancelling (level 0)", lambda: set_live(link, 0, 0, 0, 1),
             "LEAST cancelling (level 10)", lambda: set_live(link, 10, 0, 0, 1))
        ask_heard("C Quiet: level 0 <-> 10", notes)

        print("\n[D] Switching to Aware mode, then noise level MOST <-> LEAST cancelling")
        link.ask(MODE, OP_START, bytes([1, 0]))
        time.sleep(1.5)
        flip("MOST cancelling (level 0)", lambda: set_live(link, 0, 0, 0, 1),
             "LEAST cancelling (level 10)", lambda: set_live(link, 10, 0, 0, 1))
        ask_heard("D Aware: level 0 <-> 10", notes)

        print("\n[E] Back to Quiet, then spatial audio OFF <-> ON (head tracking)")
        print("    Listen for: music inside your head (OFF) vs around you, like speakers")
        print("    in a room (ON). With ON, turn your head: the music should stay in place.")
        link.ask(MODE, OP_START, bytes([0, 0]))
        time.sleep(1.5)
        flip("SPATIAL OFF", lambda: set_live(link, 0, 0, 0, 1),
             "SPATIAL ON (head tracking)", lambda: set_live(link, 0, 2, 0, 1))
        ask_heard("E Quiet: spatial off <-> on", notes)
    except KeyboardInterrupt:
        print("\nStopped early.")
    finally:
        print("\n[Restore] Putting everything back ...")
        link.ask(MODE, OP_START, bytes([o_mode, 0]))
        time.sleep(1.5)
        set_live(link, o_live[0], o_live[2], o_live[3], o_live[4])
        time.sleep(0.5)
        set_eq(link, o_eq[0], o_eq[1], o_eq[2])
        time.sleep(1.0)
        e_mode, e_live, e_eq = read_mode(link), read_live(link), read_eq(link)
        link.close()
        print("  Mode: %s   (was %s)" % (MODE_NAMES.get(e_mode, e_mode), MODE_NAMES.get(o_mode, o_mode)))
        print("  Live: %s   (was %s)" % (e_live, o_live))
        print("  EQ:   %s   (was %s)" % (e_eq, o_eq))
        ok = e_mode == o_mode and e_eq == o_eq and e_live and e_live[0] == o_live[0] \
            and e_live[2:] == o_live[2:]
        print("  Restored: %s" % ("YES" if ok else "NO - please check in the Bose app"))

    print("\nWHAT YOU HEARD")
    for section, heard in notes:
        print("  %-28s %s" % (section, heard))
    print("\nCopy everything above and send it back.")


if __name__ == "__main__":
    main()
