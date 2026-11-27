#!/usr/bin/env python3
"""news-image-20261127 — sums up Friday 27 November 2026 world news in one image.

Deterministic Python-stdlib renderer: hand-made 5x7 stroke font, flat RGB
canvas with rect/line/disc/triangle primitives, hand-rolled PNG encoder.
Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png). No network,
no time, no randomness — two runs write identical bytes.

Layout: "THE FRIDAY WORLD" broadsheet, paper theme. Navy masthead with the
date huge, a LEAD story with a drawn Nasdaq chart, four numbered stories in
a 2x2 grid with drawn pictograms, four "ALSO TODAY" tiles, sources footer.
All news verified against Reuters / BBC / Al Jazeera on 27 Nov 2026.
"""
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# --- palette ---
CREAM = (247, 242, 231)
PAPER = (255, 253, 246)
INK = (26, 26, 46)
NAVY = (20, 38, 78)
NAVY2 = (30, 52, 102)
AMBER = (217, 142, 4)
RED = (179, 38, 30)
GREY = (110, 108, 100)
TEAL = (14, 110, 96)
GREEN = (28, 120, 60)

# --- 5x7 stroke font: char -> list of strokes, each a list of (x, y) on a
# 5-wide, 7-tall grid (y grows downwards). Single-point strokes are dots.
GLYPHS = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    "B": [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)],
          [(0, 3), (3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    "C": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)]],
    "D": [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1), (4, 5), (3, 6), (0, 6)]],
    "E": [[(0, 0), (0, 6)], [(0, 0), (4, 0)], [(0, 3), (3, 3)], [(0, 6), (4, 6)]],
    "F": [[(0, 0), (0, 6)], [(0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5),
           (4, 3), (2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(0, 0), (4, 0)], [(2, 0), (2, 6)], [(0, 6), (4, 6)]],
    "J": [[(1, 0), (4, 0)], [(3, 0), (3, 6)], [(3, 6), (1, 6), (0, 5)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3)], [(1, 4), (4, 6)]],
    "L": [[(0, 0), (0, 6)], [(0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0)], [(0, 0), (2, 3), (4, 0)], [(4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0)], [(0, 0), (4, 6)], [(4, 6), (4, 0)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)]],
    "P": [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "Q": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)], [(3, 4), (4, 6)]],
    "R": [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)],
          [(2, 3), (4, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4),
           (4, 5), (3, 6), (1, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 3), (3, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    "0": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1),
           (1, 0)]],
    "1": [[(1, 1), (2, 0)], [(2, 0), (2, 6)], [(0, 6), (4, 6)]],
    "2": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 5), (0, 6),
           (4, 6)]],
    "3": [[(0, 0), (4, 0)], [(4, 0), (4, 6)], [(0, 6), (4, 6)], [(2, 3), (4, 3)]],
    "4": [[(0, 0), (0, 3), (4, 3)], [(3, 0), (3, 6)]],
    "5": [[(4, 0), (0, 0), (0, 3), (3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    "6": [[(4, 0), (3, 0), (1, 0), (0, 1), (0, 6), (1, 6), (3, 6), (4, 5),
           (4, 4), (3, 3), (1, 3), (0, 4)]],
    "7": [[(0, 0), (4, 0)], [(4, 0), (1, 6)]],
    "8": [[(1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3), (0, 4), (0, 5),
           (1, 6), (3, 6), (4, 5), (4, 4), (3, 3)]],
    "9": [[(0, 5), (0, 2), (1, 0), (3, 0), (4, 1), (4, 6), (3, 6), (1, 6)]],
    ".": [[(2, 5), (2, 5)]],
    ",": [[(2, 4), (2, 5), (1, 6)]],
    ":": [[(2, 1), (2, 1)], [(2, 5), (2, 5)]],
    ";": [[(2, 1), (2, 1)], [(2, 4), (2, 5), (1, 6)]],
    "-": [[(0, 3), (4, 3)]],
    "'": [[(2, 0), (2, 2)]],
    "%": [[(0, 0), (4, 6)], [(1, 1), (2, 1), (2, 2), (1, 2), (1, 1)],
          [(3, 4), (4, 4), (4, 5), (3, 5), (3, 4)]],
    "/": [[(4, 0), (0, 6)]],
    "(": [[(3, 0), (1, 1), (1, 5), (3, 6)]],
    ")": [[(1, 0), (3, 1), (3, 5), (1, 6)]],
    "+": [[(2, 0), (2, 6)], [(0, 3), (4, 3)]],
    "!": [[(2, 0), (2, 4)], [(2, 6), (2, 6)]],
    "?": [[(1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (2, 3)], [(2, 5), (2, 6)]],
    "\u2022": [[(2, 3), (2, 3)]],  # bullet: mid dot
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg) * (w * h)

    def _set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x0, y0, x1, y1, c):
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(self.w, x1), min(self.h, y1)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

    def disc(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            for x in range(cx - dx, cx + dx + 1):
                self._set(x, cy + dy, c)

    def line(self, x0, y0, x1, y1, c, lw=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        r = max(0, lw // 2)
        while True:
            self.disc(x0, y0, r, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def polyline(self, pts, c, lw=1):
        for a, b in zip(pts, pts[1:]):
            self.line(a[0], a[1], b[0], b[1], c, lw)

    def triangle(self, p0, p1, p2, c):
        # filled triangle via scanlines (integer math, deterministic)
        xs = sorted([p0, p1, p2], key=lambda p: p[1])
        (x0, y0), (x1, y1), (x2, y2) = xs
        def edge(xa, ya, xb, yb, y):
            if yb == ya:
                return xa
            return xa + (xb - xa) * (y - ya) / (yb - ya)
        for y in range(y0, y2 + 1):
            if y < y1:
                xa = edge(x0, y0, x1, y1, y)
                xb = edge(x0, y0, x2, y2, y)
            else:
                xa = edge(x1, y1, x2, y2, y)
                xb = edge(x0, y0, x2, y2, y)
            lo, hi = int(min(xa, xb)), int(max(xa, xb))
            for x in range(lo, hi + 1):
                self._set(x, y, c)


def text_width(s, size):
    unit = size / 7.0
    return int(len(s) * 6 * unit)


def draw_char(cv, ch, x, y, size, color):
    strokes = GLYPHS.get(ch)
    if strokes is None:
        return
    unit = size / 7.0
    lw = max(1, int(round(size / 7.0)))
    for stroke in strokes:
        if len(stroke) == 1:
            gx, gy = stroke[0]
            cv.disc(int(round(x + gx * unit)), int(round(y + gy * unit)),
                    max(1, lw // 2 + 1), color)
            continue
        pts = [(int(round(x + gx * unit)), int(round(y + gy * unit)))
               for gx, gy in stroke]
        cv.polyline(pts, color, lw)


def draw_text(cv, s, x, y, size, color):
    s = s.upper()
    unit = size / 7.0
    cx = x
    for ch in s:
        if ch == " ":
            cx += int(round(6 * unit))
            continue
        draw_char(cv, ch, cx, y, size, color)
        cx += int(round(6 * unit))
    return cx


def wrap_text(s, size, max_w):
    s = s.upper()
    words = s.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_width(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_block(cv, s, x, y, size, color, max_w, leading=None):
    lines = wrap_text(s, size, max_w)
    lh = leading if leading is not None else int(size * 1.28)
    for i, ln in enumerate(lines):
        draw_text(cv, ln, x, y + i * lh, size, color)
    return y + len(lines) * lh


def png_bytes(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- layout
def center_text(cv, s, y, size, color, x0=0, x1=W):
    w = text_width(s.upper(), size)
    draw_text(cv, s, x0 + (x1 - x0 - w) // 2, y, size, color)


def draw_chart(cv, x0, y0, x1, y1):
    """Drawn Nasdaq line chart: Wednesday plunge past -4%, then recovery."""
    cv.rect(x0, y0, x1, y1, PAPER)
    cv.rect(x0, y0, x1, y0 + 3, NAVY)
    # gridlines
    for gy in (y0 + 30, y0 + 70, y0 + 110):
        cv.line(x0 + 8, gy, x1 - 8, gy, (220, 216, 204), 1)
    # zero line (open)
    zy = y0 + 42
    cv.line(x0 + 8, zy, x1 - 8, zy, GREY, 1)
    # the day's path: open flat, plunge to -4%, claw back to near flat
    pts = [(x0 + 12, zy + 2), (x0 + 55, zy + 4), (x0 + 95, zy + 58),
           (x0 + 130, zy + 66), (x0 + 165, zy + 40), (x0 + 205, zy + 22),
           (x0 + 245, zy + 12), (x1 - 12, zy + 8)]
    cv.polyline(pts, RED, 4)
    cv.disc(pts[3][0], pts[3][1], 6, RED)
    cv.disc(pts[-1][0], pts[-1][1], 5, GREEN)
    draw_text(cv, "OPEN", x0 + 10, y0 + 8, 13, GREY)
    draw_text(cv, "-4%", pts[3][0] - 8, pts[3][1] + 12, 16, RED)
    draw_text(cv, "RECOVERED", pts[-1][0] - 78, pts[-1][1] - 22, 14, GREEN)
    draw_text(cv, "NASDAQ, WEDNESDAY", x0 + 10, y1 - 22, 14, INK)


def icon_bars(cv, x, y, s):
    # rising bars with an arrow: markets
    for i, h in enumerate((s // 3, s // 2, 2 * s // 3)):
        cv.rect(x + i * (s // 3 + 2), y + s - h, x + i * (s // 3 + 2) + s // 3,
                y + s, TEAL)
    cv.line(x + 2, y + s // 4, x + s - 4, y + 2, RED, 3)
    cv.line(x + s - 12, y + 2, x + s - 4, y + 2, RED, 3)
    cv.line(x + s - 4, y + 2, x + s - 4, y + 10, RED, 3)


def icon_factory(cv, x, y, s):
    # factory with chimney: takeover / business
    cv.rect(x + 2, y + s // 2, x + s - 2, y + s, NAVY2)
    cv.triangle((x + 2, y + s // 2), (x + s // 2, y + s // 5),
                (x + s - 2, y + s // 2), NAVY2)
    cv.rect(x + s - 12, y + 2, x + s - 6, y + s // 2, NAVY2)
    cv.rect(x + 6, y + 3 * s // 4, x + 12, y + s - 4, PAPER)
    cv.rect(x + s // 2 - 3, y + 3 * s // 4, x + s // 2 + 3, y + s - 4, PAPER)


def icon_cross(cv, x, y, s):
    # medical cross in a ring: health
    cv.disc(x + s // 2, y + s // 2, s // 2, TEAL)
    cv.disc(x + s // 2, y + s // 2, s // 2 - 3, PAPER)
    bw = s // 5
    cv.rect(x + s // 2 - bw // 2, y + s // 5, x + s // 2 + bw // 2 + 1,
            y + 4 * s // 5, RED)
    cv.rect(x + s // 5, y + s // 2 - bw // 2, x + 4 * s // 5,
            y + s // 2 + bw // 2 + 1, RED)


def icon_scales(cv, x, y, s):
    # balance scales: justice / court
    cv.line(x + s // 2, y + 4, x + s // 2, y + s - 6, INK, 3)
    cv.line(x + 4, y + 10, x + s - 4, y + 10, INK, 3)
    cv.line(x + 4, y + 10, x + 4, y + s // 2 + 6, INK, 2)
    cv.line(x + s - 4, y + 10, x + s - 4, y + s // 2 + 6, INK, 2)
    cv.triangle((x - 2, y + s // 2 + 6), (x + 10, y + s // 2 + 6),
                (x + 4, y + s - 8), RED)
    cv.triangle((x + s - 10, y + s // 2 + 6), (x + s + 2, y + s // 2 + 6),
                (x + s - 4, y + s - 8), RED)
    cv.rect(x + s // 2 - 8, y + s - 6, x + s // 2 + 8, y + s - 2, INK)


def story_cell(cv, x, y, w, h, num, kicker, headline, deck, icon_fn):
    cv.rect(x, y, x + w, y + h, PAPER)
    cv.rect(x, y, x + w, y + 5, RED)
    draw_text(cv, num, x + 16, y + 14, 30, NAVY)
    draw_text(cv, kicker, x + 62, y + 22, 15, RED)
    icon_fn(cv, x + w - 66, y + 12, 50)
    lines = wrap_text(headline, 22, w - 32)
    for i, ln in enumerate(lines):
        draw_text(cv, ln, x + 16, y + 50 + i * 27, 22, INK)
    deck_y = y + 50 + len(lines) * 27 + 6
    draw_block(cv, deck, x + 16, deck_y, 17, (64, 62, 56), w - 32, leading=21)


def tile(cv, x, y, w, h, kicker, headline):
    cv.rect(x, y, x + w, y + h, PAPER)
    cv.rect(x, y, x + w, y + 5, NAVY)
    draw_text(cv, kicker, x + 12, y + 16, 13, RED)
    draw_block(cv, headline, x + 12, y + 42, 19, INK, w - 24, leading=23)


def build():
    cv = Canvas(W, H, CREAM)
    # ---- masthead ----
    cv.rect(24, 24, 1000, 148, NAVY)
    cv.rect(24, 24, 1000, 30, AMBER)
    center_text(cv, "THE FRIDAY WORLD", 44, 52, PAPER)
    center_text(cv, "FRIDAY \u2022 27 NOVEMBER 2026", 104, 32, AMBER)
    # ---- lead ----
    cv.rect(24, 164, 1000, 404, PAPER)
    cv.rect(24, 164, 34, 404, RED)
    draw_text(cv, "LEAD \u2022 UNITED STATES", 48, 180, 18, RED)
    draw_block(cv, "TRUMP: 'A LITTLE CONCERNED' AS NVIDIA SINKS",
               48, 206, 36, INK, 610, leading=45)
    draw_chart(cv, 690, 180, 984, 340)
    draw_block(cv, "TRUMP SAYS THE MARKET 'FEELS VERY GOOD' ABOUT HUANG'S "
                   "RETURN AS NVIDIA CHIEF",
               48, 348, 19, (64, 62, 56), 928, leading=24)
    # ---- four stories, 2x2 ----
    stories = [
        ("01", "MARKETS \u2022 GLOBAL", "DOLLAR NEARS 22-MONTH PEAK",
         "AI FEARS RATTLE MARKETS; FED DEC HIKE NEAR-CERTAIN",
         icon_bars),
        ("02", "BUSINESS \u2022 TOBACCO", "IMPERIAL BRANDS IN TAKEOVER TALK",
         "SHARES +13.8%; JAPAN TOBACCO UP 2%",
         icon_factory),
        ("03", "HEALTH \u2022 BRITAIN", "NHS WARNS OF 'HORRIBLE SPIKE' IN FLU",
         "HOSPITAL ADMISSIONS SURGE AS WINTER BITES",
         icon_cross),
        ("04", "ASIA \u2022 JUSTICE", "MYANMAR REFUSES ICJ GENOCIDE RULING",
         "JUNTA WILL NOT FULLY COMPLY WITH COURT VERDICT",
         icon_scales),
    ]
    cw, ch, gx, gy = 480, 152, 16, 16
    for i, (num, kick, head, deck, icon) in enumerate(stories):
        x = 24 + (i % 2) * (cw + gx)
        y = 416 + (i // 2) * (ch + gy)
        story_cell(cv, x, y, cw, ch, num, kick, head, deck, icon)
    # ---- also today ----
    draw_text(cv, "ALSO TODAY", 24, 748, 16, RED)
    tiles = [
        ("BLACK FRIDAY", "BLACK FRIDAY SALES OPEN WORLDWIDE"),
        ("SPORT \u2022 CRICKET", "NO SANCTIONS IN SANDPAPERGATE PROBE"),
        ("LONDON", "TUBE STRIKE RUNS INTO FRIDAY COMMUTE"),
        ("EUROPE", "SERBIA SETS SNAP PRESIDENTIAL VOTE FOR 27 DEC"),
    ]
    tw, tg = 235, 12
    for i, (kick, head) in enumerate(tiles):
        tile(cv, 24 + i * (tw + tg), 768, tw, 132, kick, head)
    # ---- footer ----
    cv.line(24, 922, 1000, 922, GREY, 1)
    center_text(cv, "SOURCES: REUTERS - BBC - AL JAZEERA - AP", 936, 16, GREY)
    center_text(cv, "ALL EVENTS OF FRIDAY 27 NOVEMBER 2026", 958, 16, INK)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(build())
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)
    sys.stderr.write("wrote %d bytes\n" % len(data))


if __name__ == "__main__":
    main()
