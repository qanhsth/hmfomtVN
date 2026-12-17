#!/usr/bin/env python3
"""oam_frames.py - show the sprites that are on screen, with their real sizes and colours, taken from the ROM.

  python3 oam_frames.py --oam oam.bin --pal pal_obj.bin [--rom baserom.gba] [--out frames.png] [--scale 4]
        [--tile-base 384 --rom-base 0x74F55C]

oam.bin     = mGBA Tools > View memory > Save Range 07000000 - 07000400   (sprite list, 1024 bytes)
pal_obj.bin = mGBA Tools > View memory > Save Range 05000200 - 05000400   (sprite palettes, 512 bytes)
Take both while the screen you want (the calendar) is showing.
Tile T of video memory is looked up in the ROM at rom-base + (T - tile-base) * 32 (a sheet loaded in one piece).
Prints one line per distinct sprite picture and writes all of them to frames.png (assumes 1D tile mapping).
"""
import argparse, struct, sys, zlib

SIZES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)], 1: [(16, 8), (32, 8), (32, 16), (64, 32)], 2: [(8, 16), (8, 32), (16, 32), (32, 64)]}


def png_rgb(path, w, h, rows):
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--oam', required=True); ap.add_argument('--pal', required=True); ap.add_argument('--rom', default='baserom.gba')
    ap.add_argument('--out', default='frames.png'); ap.add_argument('--scale', type=int, default=4)
    ap.add_argument('--tile-base', type=int, default=384); ap.add_argument('--rom-base', default='0x74F55C')
    a = ap.parse_args()
    oam = open(a.oam, 'rb').read(); pal = open(a.pal, 'rb').read(); rom = open(a.rom, 'rb').read()
    rb = int(a.rom_base, 0)
    ents = []
    for i in range(128):
        a0, a1, a2 = struct.unpack_from('<HHH', oam, i * 8)
        if (a0 >> 8) & 3 in (2,) or (a0 >> 13) & 1:       # hidden / 8bpp
            continue
        shape, size = a0 >> 14, a1 >> 14
        if shape == 3:
            continue
        w, h = SIZES[shape][size]
        ents.append({'i': i, 'x': a1 & 511, 'y': a0 & 255, 'w': w, 'h': h, 'tile': a2 & 1023, 'pal': a2 >> 12,
                     'flip': (a1 >> 12 & 3) if not (a0 >> 8) & 1 else 0})
    uniq = {}
    for e in ents:
        uniq.setdefault((e['tile'], e['w'], e['h'], e['pal']), []).append(e)
    print('%d visible sprites, %d distinct pictures' % (len(ents), len(uniq)))
    print('  tile   size    pal  uses  ROM offset   first position (x,y)')
    frames = []
    for (t, w, h, p), es in sorted(uniq.items()):
        off = rb + (t - a.tile_base) * 32
        ok = t >= a.tile_base and off + w * h // 2 <= len(rom)
        print('  %4d  %2dx%-2d    %2d   %3d   %s   (%d,%d)' % (t, w, h, p, len(es), ('0x%06X' % off) if ok else '-', es[0]['x'], es[0]['y']))
        if ok:
            frames.append((t, w, h, p, off))
    if not frames:
        sys.exit('no sprite uses a tile at or after --tile-base %d' % a.tile_base)
    # draw them (1D mapping: the tiles of a sprite are one after another, row by row)
    pad, maxw = 4, 512
    x = y = rowh = 0
    place = []
    for f in frames:
        w, h = f[1], f[2]
        if x + w > maxw:
            x, y, rowh = 0, y + rowh + pad, 0
        place.append((x, y)); x += w + pad; rowh = max(rowh, h)
    W, H = maxw, y + rowh
    bg = (225, 235, 250)
    img = [[bg for _ in range(W)] for _ in range(H)]
    for (t, w, h, p, off), (px, py) in zip(frames, place):
        cols = []
        for c in range(16):
            v = struct.unpack_from('<H', pal, p * 32 + c * 2)[0]
            cols.append(((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31))
        tw = w // 8
        for k in range(w * h // 64):
            d = rom[off + k * 32:off + k * 32 + 32]
            tx, ty = (k % tw) * 8, (k // tw) * 8
            for yy in range(8):
                for xx in range(8):
                    b = d[yy * 4 + xx // 2]
                    ci = (b >> 4) if xx & 1 else (b & 15)
                    if ci:
                        img[py + ty + yy][px + tx + xx] = cols[ci]
    s = a.scale
    rows = []
    for r in img:
        line = bytearray()
        for c in r:
            line += bytes(c) * s
        rows += [line] * s
    png_rgb(a.out, W * s, H * s, rows)
    print('wrote %s (%d x %d px)' % (a.out, W * s, H * s))


if __name__ == '__main__':
    main()
