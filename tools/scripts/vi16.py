#!/usr/bin/env python3
"""
vi16.py - 16-row font data for FoMT (needs the patched glyph routines) + Vietnamese letters from JSON.

The patched game code draws glyphs of 15 rows (a 16th byte is padding): half-width glyphs are
16 bytes (8 px wide), full-width glyphs 32 bytes (16 px wide, 2 bytes per row).
Every existing glyph is moved down 3 rows (old row 0 -> new row 3), so the old 12-row glyphs keep
their look and a letter 5x10 px sits on rows 3-12, with rows 0-2 free for marks.

  python3 vi16.py init                       write vi16.json
  python3 vi16.py show ễ Ộ ợ                 text art of composed letters (16 rows x 16 columns)
  python3 vi16.py build --out data/font16 --png graphics/fonts/latin.png --wide-png graphics/fonts/latin_wide.png
  python3 vi16.py build --out data/font16 --from-png graphics/fonts/latin.png --from-wide-png graphics/fonts/latin_wide.png
  python3 vi16.py encode "Việt Nam"          game bytes of a string

Output files in --out:  font_half.bin  font_index.bin  font_wide.bin  font_wide_index.bin
Charts: latin.png = 16 x 16 cells of 8 x 16 px (cell of code C: column C%16, row C//16; row 15 of each
cell is ignored). latin_wide.png = 16 cells per row, each 16 x 16 px, in the order of "chars".
Dark pixels are lit pixels. Needs font_tool.py, font_png.py, vi_font.py and vi_wide.py.

HALF-WIDTH MODE (this version): every Vietnamese letter is an ordinary 1-byte, 8 px wide letter. Its byte
comes from "pool" in vi16.json ("auto" = free bytes, see SAFE_BYTES; letters that do not fit are dropped, see "drop"), its picture is the cell of that byte in latin.png.
latin_wide.png is no longer used.
"""
import argparse, json, os, struct, sys
from collections import Counter
import font_tool as ft, font_png as fp, vi_font as vf, vi_wide as vw

die = vf.die
LETTERS = [chr(c) for c in list(range(65, 91)) + list(range(97, 123))]
HB, WB, SH, ROWS = 16, 32, 3, 16          # bytes per glyph, top shift, rows in a cell
COLS = 16


# bytes the game itself needs (icons / symbols used by English text): never given to a Vietnamese letter
KEEP = {0xA2, 0xA3, 0xA5, 0xB1, 0xB2, 0xB3, 0xB4, 0xB6, 0xB7, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0, 0xC1, 0xC2, 0xC3}
# 81 bytes that never occur in the English dialogue/menu text and are not control codes or two-byte leads
SAFE_BYTES = [0x7F, 0x80] + list(range(0x83, 0x8C)) + list(range(0x8D, 0x99)) + [0x9B, 0x9C, 0x9D, 0x9E, 0xA0, 0xA4, 0xA6, 0xA7,
              0xA9, 0xAC, 0xAD, 0xAE, 0xAF, 0xB0, 0xB5, 0xB8, 0xB9, 0xBA, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xCA, 0xCB, 0xCE, 0xCF] \
             + list(range(0xD0, 0xED)) + [0xEE, 0xEF]
# ASCII symbols Vietnamese text does not need; the ones not on the English keyboard page become letters
ASCII_CAND = "#$%&*+/<=>@[\\]^`{|}~"      # NOT "_": 5F marks an empty slot of the name field
# when there are not enough bytes, letters are dropped in this order (after the "drop" list of vi16.json)
DROP_EXTRA = "ỸỶỴẼẺẸĨỈỊÕỎỌŨỦỤ"


def two_mark_capitals(chars):
    out = []
    for c in chars:
        if c != c.lower():
            d = vf.unicodedata.normalize("NFD", c)
            if len(d) - 1 + (1 if d[0] in "ƠƯ" else 0) >= 2:
                out.append(c)
    return out


def resolve_pool(cfg, rom):
    """Returns (chars that get a byte, their bytes, dropped chars)."""
    page0 = set(rom[0xE89B6:0xE89B6 + 186])
    ascii_ok = [ord(c) for c in ASCII_CAND if ord(c) not in page0]
    pool = list(SAFE_BYTES) + ascii_ok
    if cfg["pool"] != "auto":
        pool = [int(x, 16) for x in cfg["pool"]]
        for n in pool:
            if not 1 <= n <= 0xFE or n in KEEP or n in ft.ICON_CODES - {0xB5, 0xB8, 0xB9, 0xBA}:
                die("byte %02X is not allowed" % n)
            if 0x20 <= n <= 0x7E and chr(n) not in ASCII_CAND:
                die("byte %02X is a normal ASCII character" % n)
            if n in page0:
                die("byte %02X is on the English keyboard page" % n)
    if len(set(pool)) != len(pool):
        die("pool has duplicates")
    chars = [c for c in cfg["chars"] if c not in cfg["drop"]]
    dropped = [c for c in cfg["chars"] if c in cfg["drop"]]
    order = cfg["drop_order"] if cfg["drop_order"] else two_mark_capitals(chars)
    order = list(order) + list(DROP_EXTRA)
    while len(chars) > len(pool):
        c = next((x for x in order if x in chars and x not in cfg["keep"]), None)
        if c is None:
            die("%d letters but only %d free bytes; add letters to \"drop\" in vi16.json" % (len(chars), len(pool)))
        chars.remove(c)
        dropped.append(c)
    return chars, pool[:len(chars)], dropped


def conv_half(g12):
    return bytes(SH) + bytes(g12) + bytes(HB - SH - 12)


def conv_wide(g24):
    return bytes(2 * SH) + bytes(g24) + bytes(WB - 2 * SH - 24)


DEFAULT = {
    "_notes": [
        "Cell = 16 rows. Letters sit on rows 3-12 (descenders 13-14); marks go above the letter, bottom row of a",
        "mark = 2 rows above the letter top (1 empty row between). A shape mark (^ breve) is centred over the letter,",
        "a tone mark next to it goes on its right at the same height; a single mark is centred over the letter. dot-below is at dot_row.",
        "chars / code_pool / cell_width: as in vi_wide.json. gap: empty columns between shape and tone mark.",
        "d_bar_down: rows below the top of d where the stroke of the d-with-stroke goes.",
        "overrides: draw any character by hand as 16 rows of 16 chars.",
    ],
    "base_rom": "baserom.gba",
    "cell_width": 8,
    "gap": 0,
    "gap_upper": 1,
    "upper_shift": 2,
    "mark_dx_upper": 0,
    "mark_dx": 0,
    "mark_dx_chars": {},
    "stack_gap": 1,
    "dot_row": 14,
    "d_bar_down": 1,
    "chars": vw.default_chars(),
    "pool": "auto",
    "drop": [],
    "keep": [],
    "drop_order": [],
    "marks": {
        "circumflex": [".#.", "#.#"],
        "breve": ["#.#", ".#."],
        "acute": ["..#", ".#."],
        "grave": ["#..", ".#."],
        "hook": ["##.", ".#."],
        "tilde": [".#.#", "#.#."],
        "dot": ["##"],
    },
    "marks_upper": {
        "circumflex": [".#.", "#.#"],
        "breve": ["#.#", ".#."],
        "acute": [".#", "#."],
        "grave": ["#.", ".#"],
        "hook": ["##", ".#"],
        "tilde": [".##", "##."],
        "dot": ["##"],
    },
    "horn": [[0, 1], [1, 1]],
    "overrides": {},
}


def load_cfg(path):
    try:
        cfg = json.load(open(path, encoding="utf-8"))
    except OSError as e:
        die("%s (run 'init' first)" % e)
    except ValueError as e:
        die("%s is not valid JSON: %s" % (path, e))
    for k, v in DEFAULT.items():
        cfg.setdefault(k, v)
    for key in ("marks", "marks_upper"):
        for name in ("circumflex", "breve", "acute", "grave", "hook", "tilde", "dot"):
            if name not in cfg[key]:
                die("%s.%s is missing" % (key, name))
    cfg["chars"] = [vf.nfc(c) for c in "".join(cfg["chars"].split())]
    if len(set(cfg["chars"])) != len(cfg["chars"]):
        die("chars has duplicates")
    cfg["overrides"] = {vf.nfc(k): v for k, v in cfg["overrides"].items()}
    cfg["mark_dx_chars"] = {vf.nfc(k): v for k, v in cfg["mark_dx_chars"].items()}
    for ch, rows in cfg["overrides"].items():
        if (not isinstance(rows, list) or len(rows) != ROWS
                or any(not isinstance(r, str) or len(r) != 16 or set(r) - set("#.") for r in rows)):
            die("override for %s must be %d rows of exactly 16 characters" % (ch, ROWS))
    cfg["drop"] = [vf.nfc(c) for c in "".join(cfg["drop"]).split()] if isinstance(cfg["drop"], str) else [vf.nfc(c) for c in cfg["drop"]]
    cfg["drop_order"] = [vf.nfc(c) for c in cfg["drop_order"]]
    cfg["keep"] = [vf.nfc(c) for c in "".join(cfg["keep"])] if isinstance(cfg["keep"], list) else [vf.nfc(c) for c in cfg["keep"]]
    if "byte_pool" in cfg:
        print("note: the old 'byte_pool' key of vi16.json is ignored now (use 'pool')")
    return cfg


def base_letters(half, idx):
    """Plain letters from the ORIGINAL 12-row font, placed on a 16x16 grid (rows moved down by SH)."""
    out = {}
    for ch in LETTERS:
        s = idx[ord(ch)]
        if s < 0:
            die("the ROM has no glyph for %r" % ch)
        g = [[0] * 16 for _ in range(ROWS)]
        for r, line in enumerate(ft.to_rows(half, s)):
            for c, v in enumerate(line):
                if v == "#":
                    g[r + SH][c] = 1
        out[ch] = g
    return out


def compose(ch, base, cfg):
    if ch in (vf.D_LOW, vf.D_UP):
        b, parts = ("d" if ch == vf.D_LOW else "D"), {"stroke"}
    else:
        d = vf.unicodedata.normalize("NFD", ch)
        b = d[0]
        try:
            parts = {vf.NAMES[c] for c in d[1:]}
        except KeyError:
            die("cannot compose %r" % ch)
    if b not in base:
        die("no base letter for %r" % ch)
    g = [r[:] for r in base[b]]
    if ch != ch.lower() and cfg.get("upper_shift", 0):      # capitals: move the whole letter left (marks follow)
        lo = min(c for r in g for c in range(16) if r[c])
        sh = min(cfg["upper_shift"], lo)
        if sh:
            g = [r[sh:] + [0] * sh for r in g]
    shape = next((p for p in ("circumflex", "breve") if p in parts), None)
    tone = next((p for p in ("grave", "acute", "hook", "tilde") if p in parts), None)
    xtop = SH + 3
    if b == "i" and (shape or tone):
        for r in range(xtop):
            g[r] = [0] * 16
    top = next((r for r in range(ROWS) if any(g[r])), SH)
    base_row = SH + 9
    if "stroke" in parts:
        if b == "d":
            stem = max(c for c in range(8) if g[top][c])
            row, lo, hi = top + cfg["d_bar_down"], stem - 2, stem + 1
        else:
            row = top + (base_row - top) // 2
            stem = min(c for c in range(8) if g[row][c])
            lo, hi = stem - 1, stem + 2
        for c in range(max(0, lo), min(7, hi) + 1):
            g[row][c] = 1
    if "horn" in parts:
        rc = max(c for r in range(top, base_row + 1) for c in range(8) if g[r][c])
        for dr, dc in cfg["horn"]:
            g[top + dr][rc + dc] = 1
    body = [c for r in range(top, base_row + 1) for c in range(16) if g[r][c]]
    cx = (min(body) + max(body)) / 2
    cw = cfg["cell_width"]

    def stamp(rows, r0, c0):
        for dy, line in enumerate(rows):
            for dx, c in enumerate(line):
                if c == "#":
                    if not (0 <= r0 + dy < ROWS and 0 <= c0 + dx < cw):
                        die("%s: a mark does not fit (row %d, column %d, cell_width %d)" % (ch, r0 + dy, c0 + dx, cw))
                    g[r0 + dy][c0 + dx] = 1

    dx = cfg.get("mark_dx_upper", 0) if ch != ch.lower() else cfg.get("mark_dx", 0)   # move marks sideways (+ = right)
    dxs = dxt = dx                      # shift of the shape mark / of the tone mark
    ov = cfg.get("mark_dx_chars", {}).get(vf.nfc(ch))       # per-character setting: N (both marks) or [shape, tone]
    if isinstance(ov, (list, tuple)):
        dxs, dxt = ov[0], (ov[1] if len(ov) > 1 else ov[0])
    elif ov is not None:
        dxs = dxt = ov

    def left(width):
        return max(0, min(cw - width, int(cx - (width - 1) / 2 + 0.5)))

    def mv(x, width, dd):
        return max(0, min(cw - width, x + dd))
    m = cfg["marks_upper"] if ch != ch.lower() else cfg["marks"]   # capitals have fewer rows: own (smaller) marks
    if shape and tone and ch == ch.lower():             # lowercase: tone mark ABOVE the shape mark (6 free rows)
        ms = top - 1 - len(m[shape])
        mt = ms - cfg["stack_gap"] - len(m[tone])
        if mt < 0:
            die("%s: not enough rows above the letter for the stacked marks (lower stack_gap)" % ch)
        stamp(m[shape], ms, mv(left(len(m[shape][0])), len(m[shape][0]), dxs))
        stamp(m[tone], mt, mv(left(len(m[tone][0])), len(m[tone][0]), dxt))
    elif shape or tone:
        mh = max(len(m[p]) for p in (shape, tone) if p)
        mr = top - 1 - mh                  # one empty row between the marks and the letter
        if mr < 0:
            die("%s: not enough rows above the letter for the marks" % ch)
        if shape and tone:
            sw, tw = len(m[shape][0]), len(m[tone][0])
            if ch != ch.lower():               # capital: centre the PAIR of marks over the letter (leaves the right side free)
                gp = cfg["gap_upper"]
                tot = sw + gp + tw
                x0 = max(0, min(cw - tot, int(cx - tot / 2 + 0.5)))
                tx = x0 + sw + gp
            else:
                x0 = left(sw)                   # shape mark centred over the letter, tone mark to its right
                tx = min(x0 + sw + cfg["gap"], cw - tw)
                x0 = max(0, min(x0, tx - sw - cfg["gap"]))
            stamp(m[shape], mr + mh - len(m[shape]), mv(x0, sw, dxs))
            stamp(m[tone], mr + mh - len(m[tone]), mv(tx, tw, dxt))
        else:
            p = m[shape or tone]
            stamp(p, mr + mh - len(p), mv(left(len(p[0])), len(p[0]), dxt if tone else dxs))
    if "dot" in parts:
        p, dr = m["dot"], cfg["dot_row"]
        w = len(p[0])
        want = mv(left(w), w, dxs)
        for x in sorted(range(0, cw - w + 1), key=lambda x: (abs(x - want), x)):
            if not any(g[r][c] for r in (dr - 1, dr) for c in range(max(0, x - 1), min(16, x + w + 1))):
                want = x
                break
        stamp(p, dr, want)
    return g


def rows_of(g):
    return ["".join("#" if v else "." for v in r) for r in g]


def wide_bytes(rows):
    out = bytearray()
    for r in rows:
        v = sum(0x8000 >> i for i, c in enumerate(r) if c == "#")
        out += bytes([v >> 8, v & 255])
    return bytes(out[:WB])


def half_bytes_cell(img, code):
    x0, y0 = (code % COLS) * 8, (code // COLS) * ROWS
    return bytes(sum(0x80 >> c for c in range(8) if img[y0 + r][x0 + c]) if r < ROWS - 1 else 0 for r in range(ROWS))


def write_half_chart(path, half16, idx):
    img = [bytearray(COLS * 8) for _ in range(COLS * ROWS)]
    for code in range(1, 256):
        s = idx[code]
        if s < 0:
            continue
        for r in range(ROWS - 1):
            b = half16[s * HB + r]
            for c in range(8):
                if b & (0x80 >> c):
                    img[(code // COLS) * ROWS + r][(code % COLS) * 8 + c] = 1
    fp.write_png(path, COLS * 8, COLS * ROWS, 3, img, [(255, 255, 255), (0, 0, 0)])


def write_wide_chart(path, chars, glyphs):
    n = (len(chars) + COLS - 1) // COLS
    img = [bytearray(COLS * 16) for _ in range(n * ROWS)]
    for i, ch in enumerate(chars):
        for r, line in enumerate(glyphs[ch]):
            for c, v in enumerate(line):
                if v == "#":
                    img[(i // COLS) * ROWS + r][(i % COLS) * 16 + c] = 1
    fp.write_png(path, COLS * 16, n * ROWS, 3, img, [(255, 255, 255), (0, 0, 0)])


def read_wide_chart(path, chars, invert):
    w, h, img = fp.read_png(path, invert)
    n = (len(chars) + COLS - 1) // COLS
    if (w, h) != (COLS * 16, n * ROWS):
        die("%s is %d x %d; expected %d x %d" % (path, w, h, COLS * 16, n * ROWS))
    return {ch: ["".join("#" if img[(i // COLS) * ROWS + r][(i % COLS) * 16 + c] else "." for c in range(16))
                 for r in range(ROWS)] for i, ch in enumerate(chars)}


def cmd_init(a):
    if os.path.exists(a.config) and not a.force:
        die("%s exists; use --force to overwrite it" % a.config)
    json.dump(DEFAULT, open(a.config, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("wrote", a.config)


def cmd_show(a):
    cfg = load_cfg(a.config)
    _, half, idx = ft.load(a.base or cfg["base_rom"])
    base = base_letters(half, idx)
    for ch in map(vf.nfc, a.chars):
        rows = cfg["overrides"].get(ch) or rows_of(compose(ch, base, cfg))
        print("%s (U+%04X)" % (ch, ord(ch)))
        for i, r in enumerate(rows):
            print(r + ("   <- letter top" if i == SH else "   <- baseline" if i == SH + 9 else ""))
        print()


def half_of_rows(rows):
    """16 rows of 16 chars -> 16 bytes of an 8 px wide half-width glyph (columns 8-15 are dropped)."""
    return bytes(sum(0x80 >> i for i, c in enumerate(r[:8]) if c == "#") if k < ROWS - 1 else 0 for k, r in enumerate(rows))


def cmd_build(a):
    cfg = load_cfg(a.config)
    path = a.base or cfg["base_rom"]
    rom = vw.load_rom(path)
    _, half12, idx = ft.load(path)
    chars, pool, dropped = resolve_pool(cfg, rom)
    if dropped:
        print("dropped (no free byte): " + " ".join(dropped))
    # ---- half-width: shift every old glyph
    half = bytearray(b"".join(conv_half(half12[s * 12:(s + 1) * 12]) for s in range(ft.N_SLOTS)))
    letters = base_letters(half12, idx)
    # ---- Vietnamese letters = ordinary 1-byte letters
    cfgh = dict(cfg, cell_width=8)
    refs = Counter(g for g in idx if g >= 0)
    taken = set(refs)
    clipped, replaced, low = [], 0, 0
    codes = {}
    for ch, code in zip(chars, pool):
        rows = cfg["overrides"].get(ch) or rows_of(compose(ch, letters, cfgh))
        if any("#" in r[8:] for r in rows):
            clipped.append(ch)
        slot = next((x for x in range(ft.AUTO_FROM, ft.N_SLOTS) if x not in taken), None)
        if slot is None:
            die("no free half-width slot for %s" % ch)
        if idx[code] >= 0:
            refs[idx[code]] -= 1
            replaced += 1
        if code < 0x20:
            low += 1
        idx[code] = slot
        taken.add(slot)
        half[slot * HB:(slot + 1) * HB] = half_of_rows(rows)
        codes[ch] = "%02X" % code
    if clipped:
        print("WARNING: these letters are wider than 8 px and were cut at the right edge: " + " ".join(clipped))
    print("%d Vietnamese letters use 1-byte codes (%d replaced unused katakana/ASCII symbols, %d use bytes 01-1F)" % (len(chars), replaced, low))
    if a.from_png:
        w, h, img = fp.read_png(a.from_png, a.invert)
        if (w, h) != (COLS * 8, COLS * ROWS):
            die("%s is %d x %d; expected %d x %d (16 x 16 cells of 8 x 16)" % (a.from_png, w, h, COLS * 8, COLS * ROWS))
        n = 0
        for code in range(1, 256):
            cur = bytes(half[idx[code] * HB:(idx[code] + 1) * HB]) if idx[code] >= 0 else bytes(HB)
            new = half_bytes_cell(img, code)
            if new == cur:
                continue
            s = idx[code]
            if s < 0 or refs[s] > 1:
                slot = next((x for x in range(ft.AUTO_FROM, ft.N_SLOTS) if x not in taken), None)
                if slot is None:
                    die("no free half-width slot")
                if s >= 0:
                    refs[s] -= 1
                idx[code] = slot
                refs[slot] = 1
                taken.add(slot)
                s = slot
            half[s * HB:(s + 1) * HB] = new
            n += 1
        print("half-width cells changed in the chart: %d" % n)
    # ---- full-width font: only moved down to 16 rows (no new letters)
    table = list(struct.unpack_from("<%dh" % vw.I_N, rom, vw.I_OFF))
    wide = bytearray(b"".join(conv_wide(rom[vw.G_OFF + 24 * s:vw.G_OFF + 24 * s + 24]) for s in range(vw.G_N)))
    os.makedirs(a.out, exist_ok=True)
    ft.save(os.path.join(a.out, "font_half.bin"), half)
    ft.save(os.path.join(a.out, "font_index.bin"), struct.pack("<256h", *idx))
    ft.save(os.path.join(a.out, "font_wide.bin"), wide)
    ft.save(os.path.join(a.out, "font_wide_index.bin"), struct.pack("<%dh" % vw.I_N, *table))
    print("wrote font_half.bin (%d) font_index.bin (%d) font_wide.bin (%d) font_wide_index.bin (%d) in %s"
          % (len(half), 512, len(wide), 2 * vw.I_N, a.out))
    if a.wide_png or a.from_wide_png:
        print("note: --wide-png / --from-wide-png are ignored now; the Vietnamese letters are in the half-width chart")
    if a.png:
        if os.path.exists(a.png) and not a.force:
            die("%s exists (it may hold your edits); use --force to overwrite it" % a.png)
        write_half_chart(a.png, half, idx)
        print("wrote", a.png)
    json.dump({"codes": codes, "dropped": dropped}, open(os.path.join(a.out, "vi_wide_charmap.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="vi16.json")
    ap.add_argument("--base", help="original ROM (default: base_rom from the config)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("show"); s.add_argument("chars", nargs="+"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("build")
    s.add_argument("--out", required=True)
    s.add_argument("--png", help="write the half-width chart (e.g. graphics/fonts/latin.png)")
    s.add_argument("--wide-png", help="write the Vietnamese chart (e.g. graphics/fonts/latin_wide.png)")
    s.add_argument("--from-png", help="take half-width glyphs from this edited chart")
    s.add_argument("--from-wide-png", help="take Vietnamese glyphs from this edited chart")
    s.add_argument("--force", action="store_true", help="overwrite existing chart PNGs")
    s.add_argument("--invert", action="store_true")
    s.set_defaults(fn=cmd_build)
    s = sub.add_parser("encode"); s.add_argument("text"); s.set_defaults(fn=vw.cmd_encode)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
