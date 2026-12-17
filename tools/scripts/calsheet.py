#!/usr/bin/env python3
"""calsheet.py - the calendar's sprite sheet (digits, "Year", season names, weekday names) as an editable PNG.

  python3 calsheet.py export --pal pal_obj.bin [--rom baserom.gba] --png graphics/calendar/labels.png --bin data/calendar/labels.4bpp
  python3 calsheet.py import --png graphics/calendar/labels.png --bin data/calendar/labels.4bpp
  python3 calsheet.py translate --png graphics/calendar/labels.png --labels data/calendar/labels.txt [--font-dir data/font16]
                                 (writes the Vietnamese names into the PNG with the game's own font; then run import)
  python3 calsheet.py falltest --pal pal_obj.bin --png falltest.png      (draws the 8 tiles of "Fall" in several layouts)

The sheet is 134 tiles = 4288 bytes at ROM 0x74F55C (GBA address 0x0874F55C).  The PNG is 256 x 48 pixels, 1 pixel = 1 game pixel:
  row 1 (y 0..15):   digits 0 1 2 3 4 5 6 7 8 9, 16 px each            (you do not need to change these)
  row 2 (y 16..31):  "Year" (32) | Spring (32+16) | Summer (32+16) | Fall (16+8+8) | Winter (32+16)     joined, so a name can run across
  row 3 (y 32..47):  Sun Mon Tue Wed Thu Fri Sat, 24 px each (16 + 8)
Colour 0 is transparent in the game (shown pale blue here).  Sunday/Saturday and the digits get their red/blue from
other palettes by themselves, so draw every label with the same colours (use the dark text colours of the palette).
export writes the PNG from the ROM (and the original data as --bin); import turns your edited PNG into --bin.
The build includes --bin instead of the original bytes (see the guide).  Needs no libraries.
"""
import argparse, os, struct, sys, zlib

ROM_OFF, TILES = 0x74F55C, 134
W, H = 256, 48


def frames():
    f, t = [], 0
    def add(w, h, x, y):
        nonlocal t
        f.append((t, w, h, x, y)); t += (w // 8) * (h // 8)
    for i in range(10): add(16, 16, i * 16, 0)
    add(32, 16, 0, 16)                                  # Year
    x = 32
    for parts in ((32, 16), (32, 16), (16, 8, 8), (32, 16)):  # Spring, Summer, Fall, Winter (Fall = 16x16 + 8x16 + 8x16)
        for pw in parts:
            add(pw if pw != 8 or len(parts) < 3 else 8, 16, x, 16); x += pw
    for k in range(7):
        add(16, 16, k * 24, 32); add(8, 16, k * 24 + 16, 32)
    assert t == TILES, t
    return f


# ---------- PNG ----------
def write_png(path, w, h, rows, pal):
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
                           + chunk(b'PLTE', b''.join(bytes(c) for c in pal)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def read_png(path):
    d = open(path, 'rb').read()
    if d[:8] != b'\x89PNG\r\n\x1a\n':
        sys.exit(path + ' is not a PNG')
    p, idat, plte, trns = 8, b'', None, None
    while p + 8 <= len(d):
        n, t = struct.unpack_from('>I4s', d, p)
        if t == b'IEND':
            break
        body = d[p + 8:p + 8 + n]
        if t == b'IHDR':
            w, h, bd, ct, _, _, il = struct.unpack('>IIBBBBB', body)
        elif t == b'PLTE': plte = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif t == b'tRNS': trns = body
        elif t == b'IDAT': idat += body
        p += 12 + n
    if il:
        sys.exit('the PNG is interlaced: save it again with "interlaced" turned off')
    if bd != 8 and not (ct == 3 and bd in (1, 2, 4)):
        sys.exit('save the PNG as 8-bit (or as an indexed PNG with 16 colours)')
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    raw = zlib.decompress(idat)
    stride = (w * ch * bd + 7) // 8
    bpp = max(1, ch * bd // 8)
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if bd < 8:                                  # unpack 1/2/4-bit indexes to one byte per pixel
            m = (1 << bd) - 1
            line = bytearray((line[x * bd // 8] >> (8 - bd - (x * bd) % 8)) & m for x in range(w))
        rows.append(line)
    return w, h, ct, ch, plte, trns, rows


def palette(path, bank=3):
    pale = (225, 235, 250)
    if not path:
        return [pale] + [(255 - i * 16,) * 3 for i in range(1, 16)]
    d = open(path, 'rb').read()
    out = []
    for i in range(16):
        v = struct.unpack_from('<H', d, bank * 32 + i * 2)[0]
        out.append(((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31))
    out[0] = pale
    return out


def cmd_export(a):
    rom = open(a.rom, 'rb').read()
    data = rom[ROM_OFF:ROM_OFF + TILES * 32]
    if len(data) != TILES * 32:
        sys.exit('ROM too short')
    img = [bytearray(W) for _ in range(H)]
    for t, w, h, x, y in frames():
        for k in range((w // 8) * (h // 8)):
            tx, ty = (k % (w // 8)) * 8, (k // (w // 8)) * 8
            for yy in range(8):
                for xx in range(8):
                    b = data[(t + k) * 32 + yy * 4 + xx // 2]
                    img[y + ty + yy][x + tx + xx] = (b >> 4) if xx & 1 else (b & 15)
    write_png(a.png, W, H, img, palette(a.pal))
    os.makedirs(os.path.dirname(a.bin) or '.', exist_ok=True)
    open(a.bin, 'wb').write(data)
    print('wrote %s (%dx%d) and %s (%d bytes)' % (a.png, W, H, a.bin, len(data)))


def cmd_import(a):
    w, h, ct, ch, plte, trns, rows = read_png(a.png)
    if (w, h) != (W, H):
        sys.exit('%s is %dx%d, it must stay %dx%d' % (a.png, w, h, W, H))
    pal = palette(a.pal) if a.pal else None
    def pix(x, y):
        r = rows[y]
        if ct == 3:
            return r[x]
        v = tuple(r[x * ch:x * ch + ch])
        if ct in (4, 6) and v[-1] < 128:
            return 0
        rgb = (v[0],) * 3 if ct in (0, 4) else v[:3]
        if plte_ref is None:
            sys.exit('a non-indexed PNG needs --pal to match the colours; save as indexed (16 colours) or give --pal')
        return min(range(16), key=lambda i: sum((rgb[k] - plte_ref[i][k]) ** 2 for k in range(3)))
    plte_ref = pal if pal else (plte if ct == 3 else None)
    out = bytearray(TILES * 32)
    for t, fw, fh, x, y in frames():
        for k in range((fw // 8) * (fh // 8)):
            tx, ty = (k % (fw // 8)) * 8, (k // (fw // 8)) * 8
            for yy in range(8):
                for xx in range(0, 8, 2):
                    lo, hi = pix(x + tx + xx, y + ty + yy), pix(x + tx + xx + 1, y + ty + yy)
                    if lo > 15 or hi > 15:
                        sys.exit('the PNG uses more than 16 colours (index > 15)')
                    out[(t + k) * 32 + yy * 4 + xx // 2] = lo | hi << 4
    os.makedirs(os.path.dirname(a.bin) or '.', exist_ok=True)
    open(a.bin, 'wb').write(out)
    print('wrote %s (%d bytes)' % (a.bin, len(out)))


CANDS = [('A  16x16 + 16x16', [(16, 16), (16, 16)]), ('B  16x16 + 8x16 + 8x16', [(16, 16), (8, 16), (8, 16)]),
         ('C  32x16', [(32, 16)]), ('D  8x16 x4', [(8, 16)] * 4), ('E  16x16 + 16x8 + 16x8', [(16, 16), (16, 8), (16, 8)]),
         ('F  8x16 + 16x16 + 8x16', [(8, 16), (16, 16), (8, 16)]), ('G  32x8 + 32x8', [(32, 8), (32, 8)]),
         ('H  16x8 x4', [(16, 8)] * 4)]


def cmd_falltest(a):
    rom = open(a.rom, 'rb').read()
    base = ROM_OFF + 72 * 32                  # first tile of Fall
    pal = palette(a.pal)
    S, pad, w = 4, 6, 72
    rows_per = 18
    H2 = len(CANDS) * rows_per
    img = [bytearray(w) for _ in range(H2)]
    for ci, (name, parts) in enumerate(CANDS):
        t, x = 0, 0
        for pw, ph in parts:
            for k in range((pw // 8) * (ph // 8)):
                tx, ty = (k % (pw // 8)) * 8, (k // (pw // 8)) * 8
                for yy in range(8):
                    for xx in range(8):
                        b = rom[base + (t + k) * 32 + yy * 4 + xx // 2]
                        img[ci * rows_per + ty + yy][x + tx + xx] = (b >> 4) if xx & 1 else (b & 15)
            t += (pw // 8) * (ph // 8); x += pw
    big = [bytearray(v for p in r for v in [p] * S) for r in img for _ in range(S)]
    write_png(a.png, w * S, H2 * S, big, pal)
    print('wrote %s: layouts from top to bottom are:' % a.png)
    for ci, (name, _) in enumerate(CANDS):
        print('  row %d: %s' % (ci + 1, name))
    print('Tell me which row reads "Fall" (or send me the picture).')


# name -> (x, y, width) of the label in the PNG (the 16 px high rows)
def label_regions():
    r = {'year': (0, 16, 32), 'spring': (32, 16, 48), 'summer': (80, 16, 48), 'fall': (128, 16, 32), 'winter': (160, 16, 48)}
    for k, n in enumerate(['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']):
        r[n] = (k * 24, 32, 24)
    return r


def cmd_translate(a):
    import json
    w, h, ct, ch, plte, trns, rows = read_png(a.png)
    if ct != 3 or (w, h) != (W, H):
        sys.exit('%s must be the indexed %dx%d PNG written by "export"' % (a.png, W, H))
    rows = [bytearray(r) for r in rows]
    # the game's own half-width font: 16 bytes per glyph, 15 rows, bit 0x80 = left pixel
    half = open(os.path.join(a.font_dir, 'font_half.bin'), 'rb').read()
    idx = struct.unpack('<256h', open(os.path.join(a.font_dir, 'font_index.bin'), 'rb').read(512))
    codes = {}
    cm = os.path.join(a.font_dir, 'vi_wide_charmap.json')
    if os.path.exists(cm):
        codes = {k: int(v, 16) for k, v in json.load(open(cm, encoding='utf-8'))['codes'].items()}
    def glyph(c):
        code = codes.get(c, ord(c) if 0x20 <= ord(c) < 0x7F else None)
        if code is None or idx[code] < 0:
            return None
        g = half[idx[code] * 16:idx[code] * 16 + 15]
        cols = [x for x in range(8) if any(r & (0x80 >> x) for r in g)]
        if not cols:
            return [], 3                      # space
        lo, hi = min(cols), max(cols)
        return [[(r >> (7 - x)) & 1 for x in range(lo, hi + 1)] for r in g], hi - lo + 1
    # which palette index is the text colour?  the most frequent non-zero index of the Mon..Sat labels
    if a.fill is not None:
        fill = a.fill
    else:
        cnt = [0] * 16
        for yy in range(32, 48):
            for xx in range(24, 168):
                cnt[rows[yy][xx]] += 1
        cnt[0] = 0
        fill = max(range(16), key=lambda i: cnt[i]) or 1
    text = {}
    for ln in open(a.labels, encoding='utf-8').read().split('\n'):
        ln = ln.split('#')[0].strip()
        if '=' in ln:
            k, v = ln.split('=', 1)
            text[k.strip().lower()] = v.strip()
    reg = label_regions()
    bad = [k for k in text if k not in reg]
    if bad:
        sys.exit('unknown label name(s): %s (use year spring summer fall winter sun mon tue wed thu fri sat)' % ' '.join(bad))
    problems = []
    for name, t in text.items():
        x0, y0, rw = reg[name]
        gl = []
        for c in t:
            g = glyph(c)
            if g is None:
                problems.append('%s: no glyph for %r in the game font' % (name, c))
                break
            gl.append(g)
        else:
            gap = 1
            xb = 0 if a.thin else a.xbold
            tw = sum(g[1] + xb for g in gl) + gap * max(0, len(gl) - 1)
            if tw > rw:
                problems.append('%s = "%s" is %d px wide, the label has only %d px' % (name, t, tw, rw))
                continue
            for yy in range(16):                                    # clear the old label
                for xx in range(rw):
                    rows[y0 + yy][x0 + xx] = 0
            x = x0 + (rw - tw) // 2 if a.align == 'center' else x0
            pix = set()
            sy = 1.0 if a.thin else a.yscale
            off = 0 if a.thin else a.yoff
            for g, gw in gl:
                for yy, line in enumerate(g):
                    # source row yy -> destination rows [r0, r1) (vertical stretch), plus vbold extra rows below
                    r0 = int(round(yy * sy)) + off
                    r1 = max(r0 + 1, int(round((yy + 1) * sy)) + off)
                    if not a.thin:
                        r1 += a.vbold
                    for xx, v in enumerate(line):
                        if v:
                            for ry in range(r0, r1):
                                for bx in range(1 + xb):
                                    pix.add((x + xx + bx, y0 + ry + a.dy))
                x += gw + xb + gap
            if a.outline is not None:
                for (px, py) in list(pix):
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            q = (px + dx, py + dy)
                            if q not in pix and x0 <= q[0] < x0 + rw and y0 <= q[1] < y0 + 16:
                                rows[q[1]][q[0]] = a.outline
            for (px, py) in pix:
                if x0 <= px < x0 + rw and y0 <= py < y0 + 16:
                    rows[py][px] = fill
    write_png(a.png, W, H, rows, plte)
    print('wrote %s (text colour = palette index %d)' % (a.png, fill))
    for p in problems:
        print('  PROBLEM: ' + p)
    if problems:
        sys.exit(1)

SIZES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)], 1: [(16, 8), (32, 8), (32, 16), (64, 32)], 2: [(8, 16), (8, 32), (16, 32), (32, 64)]}


def cmd_layout(a):
    """Read the sprite list (oam.bin) taken on the calendar screen and tell, for every label, where its pieces are on the
    screen, how wide the label can be, and which part of the PNG row is really visible."""
    oam = open(a.oam, 'rb').read()
    spr = []
    for i in range(128):
        a0, a1, a2 = struct.unpack_from('<HHH', oam, i * 8)
        if (a0 >> 8) & 3 == 2 or (a0 >> 13) & 1 or a0 >> 14 == 3:
            continue
        w, h = SIZES[a0 >> 14][a1 >> 14]
        x, y = a1 & 511, a0 & 255
        if x >= 256: x -= 512
        if y >= 160: y -= 256
        spr.append((a2 & 1023, w, h, x, y, a2 >> 12))
    pieces = {}                                   # (rel tile, w, h) -> sheet x,y
    for t, w, h, x, y in frames():
        pieces[(t, w, h)] = (x, y)
    reg = label_regions()
    print('Screen = 240x160 px.  For each label: the sprite pieces as the game draws them (screen x,y, size, palette).')
    for name, (rx, ry, rw) in reg.items():
        mine = []
        for (t, w, h), (px, py) in pieces.items():
            if ry == py and rx <= px < rx + rw:
                for (tt, sw, sh, sx, sy, pal) in spr:
                    if tt - a.tile_base == t and (sw, sh) == (w, h):
                        mine.append((px - rx, w, h, sx, sy, pal))
        if not mine:
            print('%-7s not on this screen (or not found in the sprite list)' % name)
            continue
        mine.sort()
        print('%-7s PNG slot x=%d..%d (%d px wide, rows y=%d..%d)' % (name, rx, rx + rw - 1, rw, ry, ry + 15))
        prev = None
        for (ox, w, h, sx, sy, pal) in mine:
            note = ''
            if prev is not None:
                gap = sx - (prev[3] + prev[1])
                note = '   <-- %s on screen: %d px' % ('GAP' if gap > 0 else 'OVERLAP', abs(gap)) if gap else ''
            print('          PNG x+%-2d  %2dx%-2d  -> screen (%3d,%3d)  pal %d%s' % (ox, w, h, sx, sy, pal, note))
            prev = (ox, w, h, sx, sy)
    print('Rule of thumb: a label may use the PNG x-range of its slot; if a GAP/OVERLAP is shown, the pieces are not side by side')
    print('in the game, so letters must not cross the boundary between those pieces.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import', 'falltest', 'translate', 'layout'])
    ap.add_argument('--rom', default='baserom.gba'); ap.add_argument('--png', default=''); ap.add_argument('--bin', default='')
    ap.add_argument('--labels', default='data/calendar/labels.txt'); ap.add_argument('--font-dir', default='data/font16')
    ap.add_argument('--fill', type=int); ap.add_argument('--outline', type=int); 
    ap.add_argument('--thin', action='store_true', help='use the thin game font as it is (no stretching / bolding)')
    ap.add_argument('--xbold', type=int, default=1, help='extra pixels added to the right of every pixel (stroke width), default 1')
    ap.add_argument('--vbold', type=int, default=1, help='extra rows added below every pixel (bar thickness), default 1')
    ap.add_argument('--yscale', type=float, default=1.2, help='vertical stretch of the font, default 1.2')
    ap.add_argument('--yoff', type=int, default=-2, help='vertical offset applied after stretching, default -2')
    ap.add_argument('--dy', type=int, default=0); ap.add_argument('--align', choices=['center', 'left'], default='center')
    ap.add_argument('--oam', default='oam.bin'); ap.add_argument('--tile-base', type=int, default=384)
    ap.add_argument('--pal', help='pal_obj.bin: colours of palette bank 3 are used for the PNG')
    a = ap.parse_args()
    if a.cmd not in ('falltest', 'translate', 'layout') and not a.bin:
        sys.exit('--bin is required')
    {'export': cmd_export, 'import': cmd_import, 'falltest': cmd_falltest, 'translate': cmd_translate, 'layout': cmd_layout}[a.cmd](a)


if __name__ == '__main__':
    main()
