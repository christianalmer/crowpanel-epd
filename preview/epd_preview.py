"""Pixel-accurate preview harness for CrowPanel 2.13" e-paper layouts.

Parses the actual Adafruit GFX font headers and replicates GFX rendering
(fonts, fillRoundRect) on a 1-bit 250x122 canvas, so PNGs match the panel
pixel for pixel. Projects import this and define their own draw_layout().

Usage from a project:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path.home() / "Documents/Arduino/libraries/crowpanel-epd/preview"))
    from epd_preview import Canvas, load_font, write_png
"""

import re
from pathlib import Path

GFX_DIR = Path.home() / "Documents/Arduino/libraries/Adafruit_GFX_Library"
FONT_DIR = GFX_DIR / "Fonts"
W, H = 250, 122
SCALE = 4

_font_cache = {}
_classic_font = None


def _load_classic():
    """The 5x7 'classic' GFX font (glcdfont.c): 5 column bytes per char."""
    global _classic_font
    if _classic_font is None:
        text = (GFX_DIR / "glcdfont.c").read_text()
        body = re.search(r"font\[\]\s*PROGMEM\s*=\s*\{(.*?)\};", text, re.S).group(1)
        _classic_font = [int(v, 16) for v in re.findall(r"0x([0-9A-Fa-f]{2})", body)]
    return _classic_font


def load_font(name):
    """name: header basename without .h, e.g. 'FreeSansBold24pt7b'."""
    if name in _font_cache:
        return _font_cache[name]
    text = (FONT_DIR / f"{name}.h").read_text()
    bitmaps = [int(v, 16) for v in re.findall(r"0x([0-9A-Fa-f]{2})",
               re.search(r"Bitmaps\[\]\s*PROGMEM\s*=\s*\{(.*?)\};", text, re.S).group(1))]
    glyphs = []
    for m in re.finditer(r"\{\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(-?\d+),\s*(-?\d+)\s*\}",
                         re.search(r"Glyphs\[\]\s*PROGMEM\s*=\s*\{(.*?)\};", text, re.S).group(1)):
        glyphs.append(tuple(int(g) for g in m.groups()))
    meta = re.search(r"\{\s*\(uint8_t\s*\*\)\S+,\s*\(GFXglyph\s*\*\)\S+,\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(\d+)\s*\}", text)
    font = {"bitmaps": bitmaps, "glyphs": glyphs,
            "first": int(meta.group(1), 16), "last": int(meta.group(2), 16),
            "y_advance": int(meta.group(3))}
    _font_cache[name] = font
    return font


class Canvas:
    """1-bit canvas with Adafruit GFX drawing semantics (1 = black)."""

    def __init__(self):
        self.px = [[0] * W for _ in range(H)]

    def set(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = color

    def fill_rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def _quad(self, x0, y0, r, quads, color):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    if (dx <= 0 and dy <= 0 and 1 in quads) or \
                       (dx >= 0 and dy <= 0 and 2 in quads) or \
                       (dx <= 0 and dy >= 0 and 3 in quads) or \
                       (dx >= 0 and dy >= 0 and 4 in quads):
                        self.set(x0 + dx, y0 + dy, color)

    def fill_round_rect(self, x, y, w, h, r, color):
        self.fill_rect(x + r, y, w - 2 * r, h, color)
        self.fill_rect(x, y + r, r, h - 2 * r, color)
        self.fill_rect(x + w - r, y + r, r, h - 2 * r, color)
        self._quad(x + r, y + r, r, {1}, color)
        self._quad(x + w - r - 1, y + r, r, {2}, color)
        self._quad(x + r, y + h - r - 1, r, {3}, color)
        self._quad(x + w - r - 1, y + h - r - 1, r, {4}, color)

    def draw_char(self, font_name, x, y, ch, color):
        f = load_font(font_name)
        code = ord(ch)
        if not (f["first"] <= code <= f["last"]):
            return x
        off, gw, gh, x_adv, x_off, y_off = f["glyphs"][code - f["first"]]
        bit = 0
        for yy in range(gh):
            for xx in range(gw):
                if f["bitmaps"][off + bit // 8] & (0x80 >> (bit % 8)):
                    self.set(x + x_off + xx, y + y_off + yy, color)
                bit += 1
        return x + x_adv

    def text(self, font_name, x, y, s, color):
        for ch in s:
            x = self.draw_char(font_name, x, y, ch, color)
        return x

    def text_width(self, font_name, s):
        f = load_font(font_name)
        return sum(f["glyphs"][ord(c) - f["first"]][3] for c in s
                   if f["first"] <= ord(c) <= f["last"])

    def text_classic(self, x, y, s, color):
        """GFX classic 5x7 font, size 1. Matches setFont(nullptr) + setCursor:
        (x, y) is the glyph TOP-LEFT (not a baseline); advance is 6px/char."""
        font = _load_classic()
        for ch in s:
            base = ord(ch) * 5
            for i in range(5):
                col = font[base + i] if base + 5 <= len(font) else 0
                for j in range(8):
                    if col & (1 << j):
                        self.set(x + i, y + j, color)
            x += 6
        return x

    @staticmethod
    def text_classic_width(s):
        return len(s) * 6 - 1 if s else 0


def write_png(path, states, scale=SCALE):
    """Render a list of Canvas objects stacked vertically into a PNG."""
    import zlib, struct
    gap = 12
    img_w = W * scale + 2 * gap
    img_h = (H * scale + gap) * len(states) + gap
    rows = [[200] * img_w for _ in range(img_h)]

    for i, canvas in enumerate(states):
        oy = gap + i * (H * scale + gap)
        for y in range(H * scale):
            for x in range(W * scale):
                v = 30 if canvas.px[y // scale][x // scale] else 245
                rows[oy + y][gap + x] = v

    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data))

    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", img_w, img_h, 8, 0, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(raw)))
        fh.write(chunk(b"IEND", b""))
