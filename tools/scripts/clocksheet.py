#!/usr/bin/env python3
"""clocksheet.py - the HUD clock font (gClockFont, ROM 0x75A440, 0x1004 bytes = 128 tiles of 8x8, 4 bpp).

  export     ROM -> PNG (128x64 = 16 x 8 tiles) + .4bpp           (--preview adds a zoomed copy with tile numbers)
  import     PNG -> .4bpp
  translate  draws Vietnamese words (AM/PM and the weekdays) into the PNG
  info       prints the position and size of every slot / tile

  python3 clocksheet.py export    --rom baserom.gba --png graphics/clock/clockfont.png --bin data/clock/clockfont.4bpp --pal pal_hud.bin --bank 13 --preview preview.png
  python3 clocksheet.py translate --rom baserom.gba --png graphics/clock/clockfont.png --labels data/clock/clock.txt
  python3 clocksheet.py import    --png graphics/clock/clockfont.png --bin data/clock/clockfont.4bpp
  python3 clocksheet.py info      --png graphics/clock/clockfont.png [--tiles] [--tile N]

The PNG is 128x64 px.  Tile n is at x = (n % 16) * 8, y = (n // 16) * 8.  Keep the 16 colours (indexed) and the size.
After import:  touch asm/data/data_0813B288.s ; make   (see GUIDE.md for the .incbin lines).

clock.txt:   "slot.style = thinner" (bold / thin / thinner) sets the stroke for the letters drawn in that slot only.
             one "slot = text" per line, e.g.   mon = T2   or   am = SA   (see SLOTS below for the names).
             "slot.tiles = 30 31" changes the tiles that a slot uses.
"""
import argparse, os, struct, sys, zlib
import calsheet as cs

ROM_OFF, TILES, W, H = 0x75A440, 128, 128, 64

# slot -> tiles it is drawn with (ROM order).  A word is the tiles side by side, 8 px each.
SLOTS = {
    'am': [28, 29], 'pm': [30, 31],      # pm needs the code edit in the GUIDE (originally [30, 29]: the "M" was shared)
    'sun': [96, 97, 98], 'mon': [99, 100, 101], 'tue': [102, 103, 104], 'wed': [105, 106, 107],
    'thu': [108, 109, 110], 'fri': [111, 112, 113], 'sat': [114, 115, 116],
}
DEFAULT = {'am': 'SA', 'pm': 'CH', 'sun': 'CN', 'mon': 'T2', 'tue': 'T3', 'wed': 'T4', 'thu': 'T5', 'fri': 'T6', 'sat': 'T7'}

# letters that are not in the ROM font, drawn in the same style (7 x 7, strokes 2 px; the shadow is added by the script)
HAND = {
    'C': ['.#####.', '##...##', '##.....', '##.....', '##.....', '##...##', '.#####.'],
    'H': ['##...##', '##...##', '##...##', '#######', '##...##', '##...##', '##...##'],
    'N': ['##...##', '###..##', '####.##', '##.####', '##..###', '##...##', '##...##'],
}
# thinner versions of the S of "Sun" (which has 2 px strokes everywhere)
THIN_S = {
    'thin':    ['.#####.', '##...##', '##.....', '.#####.', '.....##', '##...##', '.#####.'],
    'thinner': ['.#####.', '#.....#', '#......', '.#####.', '......#', '#.....#', '.#####.'],
}
# the same letters with 1 px strokes (used with --s thinner)
THINNER_HAND = {
    'C': ['.#####.', '#.....#', '#......', '#......', '#......', '#.....#', '.#####.'],
    'H': ['#.....#', '#.....#', '#.....#', '#######', '#.....#', '#.....#', '#.....#'],
    'N': ['#.....#', '##....#', '#.#...#', '#..#..#', '#...#.#', '#....##', '#.....#'],
}
SHADOW = ((1, 0), (0, 1), (1, 1))                 # the shadow of a lit pixel falls right, below and below-right


def rom_tile(rom, t):
    d = rom[ROM_OFF + t * 32:ROM_OFF + t * 32 + 32]
    return [[(d[y * 4 + x // 2] >> 4) if x & 1 else (d[y * 4 + x // 2] & 15) for x in range(8)] for y in range(8)]


def strip(rom, tiles):
    rows = [[] for _ in range(8)]
    for t in tiles:
        tl = rom_tile(rom, t)
        for y in range(8):
            rows[y] += tl[y]
    return rows


def fill_shadow(rom):
    """the first lit pixel of the digit 8 is always a fill pixel; the other colour is the shadow"""
    tl = rom_tile(rom, 8)
    flat = [v for r in tl for v in r if v]
    fill = flat[0]
    sh = [v for v in flat if v != fill]
    return fill, (sh[0] if sh else fill)


def runs(mask):
    """mask rows -> list of (first col, last col) of the column groups that have a lit pixel"""
    cols = [any(r[x] for r in mask) for x in range(len(mask[0]))]
    out, s = [], None
    for x, c in enumerate(cols + [False]):
        if c and s is None: s = x
        if not c and s is not None: out.append((s, x - 1)); s = None
    return out


def components(mask):
    """groups of touching (8-neighbour) lit pixels, left-most first; each group is a set of (x, y)"""
    h, w = len(mask), len(mask[0])
    seen, out = set(), []
    for x in range(w):
        for y in range(h):
            if mask[y][x] and (x, y) not in seen:
                grp, todo = set(), [(x, y)]
                while todo:
                    p = todo.pop()
                    if p in grp: continue
                    grp.add(p); seen.add(p)
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            q = (p[0] + dx, p[1] + dy)
                            if 0 <= q[0] < w and 0 <= q[1] < h and mask[q[1]][q[0]] and q not in grp: todo.append(q)
                out.append(grp)
    out.sort(key=lambda gp: min(p[0] for p in gp))
    return out


def glyph_from(rows, fill, run):
    """the fill pixels of rows[*][run[0]..run[1]] as a list of strings of '#' and '.'"""
    return [''.join('#' if rows[y][x] == fill else '.' for x in range(run[0], run[1] + 1)) for y in range(8)]


def font(rom, s_style='thin'):
    fill, sh = fill_shadow(rom)
    g = {}
    for d in range(10):
        tl = rom_tile(rom, d)
        m = [[v == fill for v in r] for r in tl]
        r = runs(m)
        g[str(d)] = glyph_from(tl, fill, (r[0][0], r[-1][1]))
    for ch, tile in (('A', 28), ('M', 29), ('P', 30)):
        tl = rom_tile(rom, tile)
        r = runs([[v == fill for v in row] for row in tl])
        g[ch] = glyph_from(tl, fill, (r[0][0], r[-1][1]))
    for ch, tiles in (('S', SLOTS['sun']), ('T', SLOTS['tue'])):          # first letter of "Sun" and "Tue"
        st = strip(rom, tiles)
        comp = components([[v == fill for v in row] for row in st])[0]    # the left-most group of touching lit pixels
        x0, x1 = min(p[0] for p in comp), max(p[0] for p in comp)
        g[ch] = [''.join('#' if (x, y) in comp else '.' for x in range(x0, x1 + 1)) for y in range(8)]
    for ch, rows in HAND.items():
        g[ch] = rows + ['.' * len(rows[0])]
    if s_style in THIN_S:
        g['S'] = THIN_S[s_style] + ['.' * 7]
    if s_style == 'thinner':
        for ch, rows in THINNER_HAND.items():
            g[ch] = rows + ['.' * 7]
    return g, fill, sh


def trim(gl):
    """drop empty rows at the bottom (keep the height of the lit rows)"""
    while gl and '#' not in gl[-1]: gl = gl[:-1]
    return gl


def render(word, g, fill, sh, width_px, align='center', gap=1, dx=0):
    """word -> 8 rows of width_px indexes (0 = transparent).  Returns (rows, x0, used_width)"""
    for c in word:
        if c not in g:
            sys.exit("the letter '%s' is not available (have: %s)" % (c, ' '.join(sorted(g))))
    gls = [trim(g[c]) for c in word]
    used = sum(len(x[0]) for x in gls) + gap * (len(gls) - 1) + 1     # + 1 column for the shadow of the last letter
    x0 = (width_px - used) // 2 if align == 'center' else 0
    x0 += dx
    rows = [[0] * width_px for _ in range(8)]
    lit = set()
    x = x0
    for gl in gls:
        for y, line in enumerate(gl):
            for i, ch in enumerate(line):
                if ch == '#': lit.add((x + i, y))
        x += len(gl[0]) + gap
    for (px, py) in lit:
        if 0 <= px < width_px and 0 <= py < 8: rows[py][px] = fill
    for (px, py) in lit:
        for ddx, ddy in SHADOW:
            qx, qy = px + ddx, py + ddy
            if 0 <= qx < width_px and 0 <= qy < 8 and (qx, qy) not in lit: rows[qy][qx] = sh
    return rows, x0, used


def parse_labels(path):
    words, tiles, styles = dict(DEFAULT), {k: list(v) for k, v in SLOTS.items()}, {}
    if path and os.path.exists(path):
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            line = line.split('#')[0].strip()
            if not line: continue
            if '=' not in line: sys.exit('%s:%d: expected "slot = text"' % (path, n))
            k, v = [s.strip() for s in line.split('=', 1)]
            if k.endswith('.style'):
                k = k[:-6].lower()
                if k not in SLOTS: sys.exit('%s:%d: unknown slot %s' % (path, n, k))
                if v not in ('bold', 'thin', 'thinner'): sys.exit('%s:%d: style must be bold, thin or thinner' % (path, n))
                styles[k] = v
            elif k.endswith('.tiles'):
                k = k[:-6].lower()
                if k not in SLOTS: sys.exit('%s:%d: unknown slot %s' % (path, n, k))
                tiles[k] = [int(s) for s in v.split()]
            else:
                k = k.lower()
                if k not in SLOTS: sys.exit('%s:%d: unknown slot "%s" (use: %s)' % (path, n, k, ' '.join(SLOTS)))
                words[k] = v
    elif path:
        print('(no %s: using the default words)' % path)
    return words, tiles, styles


def tile_xy(t):
    return (t % 16) * 8, (t // 16) * 8


def get_tile(rows, t):
    x, y = tile_xy(t)
    return [list(rows[y + j][x:x + 8]) for j in range(8)]


def set_tile(rows, t, px):
    x, y = tile_xy(t)
    for j in range(8):
        for i in range(8): rows[y + j][x + i] = px[j][i]


def bbox(px):
    pts = [(x, y) for y, r in enumerate(px) for x, v in enumerate(r) if v]
    if not pts: return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


FONT3 = {'0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111', '4': '101101111001001',
         '5': '111100111001111', '6': '111100111101111', '7': '111001001001001', '8': '111101111101111', '9': '111101111001111'}


def write_preview(path, img, pal, labels=True):
    s, gap, top = 6, 3, 14
    cw, chh = 8 * s + gap, 8 * s + gap + top
    PW, PH = 16 * cw + gap, 8 * chh + gap
    rgb = [bytearray(bytes((255, 120, 120)) * PW) for _ in range(PH)]
    for t in range(TILES):
        tx, ty = t % 16, t // 16
        ox, oy = gap + tx * cw, gap + ty * chh + top
        for y in range(8 * s):
            for x in range(8 * s):
                c = pal[img[ty * 8 + y // s][tx * 8 + x // s]]
                rgb[oy + y][(ox + x) * 3:(ox + x) * 3 + 3] = bytes(c)
        if labels:                                    # tile number above the tile, 3x5 font at 2x
            lx = ox
            for ch in str(t):
                for j in range(5):
                    for i in range(3):
                        if FONT3[ch][j * 3 + i] == '1':
                            for a in range(2):
                                for b in range(2):
                                    rgb[oy - top + 2 + j * 2 + a][(lx + i * 2 + b) * 3:(lx + i * 2 + b) * 3 + 3] = bytes((0, 0, 0))
                lx += 8
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(r) for r in rgb)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', PW, PH, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def cmd_export(a):
    rom = open(a.rom, 'rb').read()
    data = rom[ROM_OFF + a.header:ROM_OFF + a.header + TILES * 32]
    if len(data) < TILES * 32: sys.exit('%s is too short (is it the real baserom.gba?)' % a.rom)
    img = [bytearray(W) for _ in range(H)]
    for t in range(TILES):
        tx, ty = (t % 16) * 8, (t // 16) * 8
        for y in range(8):
            for x in range(8):
                b = data[t * 32 + y * 4 + x // 2]
                img[ty + y][tx + x] = (b >> 4) if x & 1 else (b & 15)
    pal = cs.palette(a.pal, a.bank)
    cs.write_png(a.png, W, H, img, pal)
    os.makedirs(os.path.dirname(a.bin) or '.', exist_ok=True)
    open(a.bin, 'wb').write(data)
    if a.preview: write_preview(a.preview, img, pal)
    print('wrote %s (%dx%d), %s (%d bytes)' % (a.png, W, H, a.bin, len(data)))


def load_png(path):
    w, h, ct, ch, plte, trns, rows = cs.read_png(path)
    if (w, h) != (W, H) or ct != 3:
        sys.exit('%s must be the indexed %dx%d PNG written by export' % (path, W, H))
    return rows, plte


def cmd_import(a):
    rows, _ = load_png(a.png)
    out = bytearray(TILES * 32)
    for t in range(TILES):
        tx, ty = (t % 16) * 8, (t // 16) * 8
        for y in range(8):
            for x in range(0, 8, 2):
                lo, hi = rows[ty + y][tx + x], rows[ty + y][tx + x + 1]
                if lo > 15 or hi > 15: sys.exit('the PNG uses more than 16 colours')
                out[t * 32 + y * 4 + x // 2] = lo | hi << 4
    os.makedirs(os.path.dirname(a.bin) or '.', exist_ok=True)
    open(a.bin, 'wb').write(out)
    print('wrote %s (%d bytes)' % (a.bin, len(out)))


def cmd_translate(a):
    rom = open(a.rom, 'rb').read()
    g, fill, sh = font(rom, a.s)
    rows, plte = load_png(a.png)
    words, tiles, styles = parse_labels(a.labels)
    fonts = {a.s: (g, fill, sh)}
    written, skipped = {}, []
    print('colours: fill = index %d, shadow = index %d' % (fill, sh))
    print('%-4s %-6s %-12s %s' % ('slot', 'text', 'tiles', 'width used / slot -> x from..to'))
    for slot in SLOTS:
        word, tl = words[slot], tiles[slot]
        if not word: continue
        wpx = 8 * len(tl)
        st = styles.get(slot, a.s)
        if st not in fonts: fonts[st] = font(rom, st)
        gg, ff, ss = fonts[st]
        px, x0, used = render(word, gg, ff, ss, wpx, a.align, a.gap, a.dx)
        if used + a.dx > wpx or x0 < 0:
            print('%-4s %-6s %-12s TOO WIDE: needs %d px, the slot has %d px (use shorter text or --gap 0)' % (slot, word, ' '.join(map(str, tl)), used, wpx))
            skipped.append(slot)
            continue
        new = {t: [r[8 * i:8 * i + 8] for r in px] for i, t in enumerate(tl)}
        clash = [t for t in tl if t in written and written[t][1] != new[t]]
        if clash:
            print('%-4s %-6s %-12s NOT DRAWN: tile %s is already used by "%s" with other letters' % (slot, word, ' '.join(map(str, tl)), ' '.join(map(str, clash)), written[clash[0]][0]))
            skipped.append(slot)
            continue
        for t in tl:
            written[t] = (slot, new[t])
            set_tile(rows, t, new[t])
        print('%-4s %-6s %-12s %2d / %2d px   x %d..%d' % (slot, word, ' '.join(map(str, tl)), used, wpx, x0, x0 + used - 1))
    cs.write_png(a.png, W, H, rows, plte)
    print('wrote %s' % a.png)
    print('next: python3 clocksheet.py import --png %s --bin data/clock/clockfont.4bpp' % a.png)


def cmd_info(a):
    rows, _ = load_png(a.png)
    if a.tile is not None:
        px = get_tile(rows, a.tile)
        x, y = tile_xy(a.tile)
        print('tile %d at PNG x=%d y=%d (8x8)' % (a.tile, x, y))
        for r in px: print(' '.join('%2d' % v if v else ' .' for v in r))
        return
    print('PNG is %dx%d px = 16 x 8 tiles; tile n is at x = (n %% 16) * 8, y = (n // 16) * 8\n' % (W, H))
    print('%-4s %-12s %-20s %-9s %s' % ('slot', 'tiles', 'PNG position (x,y)', 'slot size', 'what is drawn (width x height, from..to)'))
    for slot, tl in SLOTS.items():
        pos = ' '.join('(%d,%d)' % tile_xy(t) for t in tl)
        strip_px = [sum((get_tile(rows, t)[j] for t in tl), []) for j in range(8)]
        bb = bbox(strip_px)
        what = '-' if not bb else '%d x %d   x %d..%d  y %d..%d' % (bb[1] - bb[0] + 1, bb[3] - bb[2] + 1, bb[0], bb[1], bb[2], bb[3])
        print('%-4s %-12s %-20s %-9s %s' % (slot, ' '.join(map(str, tl)), pos, '%dx8' % (8 * len(tl)), what))
        if a.verbose: print('     tiles at ' + pos)
    if a.tiles:
        print('\n%-5s %-9s %s' % ('tile', 'x,y', 'content (width x height, from..to)'))
        for t in range(TILES):
            bb = bbox(get_tile(rows, t))
            x, y = tile_xy(t)
            print('%-5d %-9s %s' % (t, '%d,%d' % (x, y), 'empty' if not bb else '%d x %d   x %d..%d  y %d..%d' % (bb[1] - bb[0] + 1, bb[3] - bb[2] + 1, bb[0], bb[1], bb[2], bb[3])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import', 'translate', 'info'])
    ap.add_argument('--rom', default='baserom.gba'); ap.add_argument('--png', required=True); ap.add_argument('--bin', default='data/clock/clockfont.4bpp')
    ap.add_argument('--pal'); ap.add_argument('--bank', type=int, default=13); ap.add_argument('--preview')
    ap.add_argument('--header', type=int, default=0, help='bytes before the first tile (default 0)')
    ap.add_argument('--labels', default='data/clock/clock.txt')
    ap.add_argument('--align', choices=['center', 'left'], default='center'); ap.add_argument('--gap', type=int, default=1, help='empty columns between letters (default 1)')
    ap.add_argument('--s', choices=['thin', 'thinner', 'bold'], default='thin', help='stroke of the drawn letters: thin (default: S with 1 px bars), thinner (S, C, H, N with 1 px strokes everywhere) or bold (S as in the game)')
    ap.add_argument('--dx', type=int, default=0, help='move every word right (+) or left (-) by N px')
    ap.add_argument('--tiles', action='store_true', help='info: also list all 128 tiles'); ap.add_argument('--tile', type=int, help='info: print the pixels of one tile')
    ap.add_argument('-v', '--verbose', action='store_true')
    a = ap.parse_args()
    {'export': cmd_export, 'import': cmd_import, 'translate': cmd_translate, 'info': cmd_info}[a.cmd](a)


if __name__ == '__main__':
    main()
