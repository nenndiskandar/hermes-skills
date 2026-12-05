#!/usr/bin/env python3
"""Render terminal ANSI QR art (half-block style) into a scannable PNG.

Usage:
    ansi-qr-to-png.py <input.txt> <out.png> [--scale 8] [--quiet 4]
    some-cli --qr | ansi-qr-to-png.py - out.png

Handles plain block art (`█ ▀ ▄` with spaces) and colour-coded art where dark
modules are printed with ANSI 30 on white (47) and light modules with 37.
Verifies the output with zbarimg when present: a QR that fails to decode looks
fine to the eye.
"""

import argparse
import re
import shutil
import subprocess
import sys

from PIL import Image

ANSI_RE = re.compile(r"\x1b\[([0-9;]*)m")
BLOCKS = "█▀▄ "


def parse_art(text: str):
    """Return glyph lines of (char, dark) cells."""
    lines, cells = [], []
    fg = "black"
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\x1b":
            m = ANSI_RE.match(text, i)
            if m:
                for code in m.group(1).split(";"):
                    if code == "30":
                        fg = "black"
                    elif code == "37":
                        fg = "white"
                i = m.end()
                continue
        if ch == "\n":
            lines.append(cells)
            cells = []
        elif ch in BLOCKS:
            cells.append((ch, fg == "black"))
        i += 1
    if cells:
        lines.append(cells)
    return [ln for ln in lines if any(c[0] != " " for c in ln)]


def to_modules(lines):
    width = max(len(ln) for ln in lines)
    rows = []
    for ln in lines:
        top, bottom = [], []
        for idx in range(width):
            ch, dark = ln[idx] if idx < len(ln) else (" ", False)
            top.append(dark and ch in "█▀")
            bottom.append(dark and ch in "█▄")
        rows.append(top)
        rows.append(bottom)
    while rows and not any(rows[-1]):
        rows.pop()
    return rows, width


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("output")
    ap.add_argument("--scale", type=int, default=8)
    ap.add_argument("--quiet", type=int, default=4)
    args = ap.parse_args()

    text = sys.stdin.read() if args.source == "-" else open(args.source, encoding="utf-8").read()
    lines = parse_art(text)
    if not lines:
        print("no QR block characters found", file=sys.stderr)
        return 2

    rows, width = to_modules(lines)
    height = len(rows)
    quiet, scale = args.quiet, args.scale
    img = Image.new("L", ((width + 2 * quiet) * scale, (height + 2 * quiet) * scale), 255)
    px = img.load()
    for y, row in enumerate(rows):
        for x, dark in enumerate(row):
            if dark:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + quiet) * scale + dx, (y + quiet) * scale + dy] = 0
    img.save(args.output)
    print(f"wrote {args.output}  modules={width}x{height}  pixels={img.size[0]}x{img.size[1]}")
    if abs(width - height) > 1:
        print("warning: module grid is not square — parsing probably misaligned", file=sys.stderr)

    if shutil.which("zbarimg"):
        out = subprocess.run(["zbarimg", "--raw", args.output], capture_output=True, text=True)
        decoded = (out.stdout or "").strip()
        print(f"decode: {decoded[:200] if decoded else 'FAIL — do not send this image'}")
        return 0 if decoded else 1
    print("zbarimg not found; install zbar-tools to verify", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
