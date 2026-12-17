#!/usr/bin/env python3
"""rom_tiles.py - draw 4bpp tiles stored in the ROM as a PNG, so you can see what they are.

  python3 rom_tiles.py export --offset 0x74F55C --tiles 160 [--width 16] [--pal pal_obj.bin --bank 0] [--out tiles.png]

--offset  ROM offset of the first tile   --tiles  how many 8x8 tiles (32 bytes each)   --width  tiles per row in the PNG
--scale N  enlarge each pixel N times (default 4)   --all-banks  write one PNG per palette bank (0-15) so you can pick
          the one with the right colours
--pal     a palette dump (mGBA memory viewer, "Save Range" 05000200-05000400 for sprites, 05000000-05000200 for the
          background); --bank = which 16-colour palette of it to use (0-15).  Without --pal a grey ramp is used.
Needs no libraries (writes the PNG itself).
"""
import argparse, struct, sys, zlib


def png(path, w, h, rows, pal, scale=1):
    if scale > 1:
        rows = [bytearray(v for p in r for v in [p] * scale) for r in rows for _ in range(scale)]
        w, h = w * scale, h * scale
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    plte = b''.join(bytes(c) for c in pal)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
                           + chunk(b'PLTE', plte) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def palette(path, bank):
    if not path:
        return [(225, 235, 250)] + [(255 - i * 16, 255 - i * 16, 255 - i * 16) for i in range(1, 16)]
    d = open(path, 'rb').read()
    out = []
    for i in range(16):
        v = struct.unpack_from('<H', d, bank * 32 + i * 2)[0]
        out.append(((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31))
    out[0] = (225, 235, 250)          # colour 0 is transparent in the game: shown as pale blue here
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export'])
    ap.add_argument('--rom', default='baserom.gba'); ap.add_argument('--offset', required=True)
    ap.add_argument('--tiles', type=int, required=True); ap.add_argument('--width', type=int, default=16)
    ap.add_argument('--pal'); ap.add_argument('--bank', type=int, default=0); ap.add_argument('--scale', type=int, default=4); ap.add_argument('--all-banks', action='store_true'); ap.add_argument('--out', default='tiles.png')
    a = ap.parse_args()
    rom = open(a.rom, 'rb').read()
    off = int(a.offset, 0)
    n = a.tiles
    W = a.width
    H = (n + W - 1) // W
    rows = [bytearray(W * 8) for _ in range(H * 8)]
    for t in range(n):
        d = rom[off + 32 * t:off + 32 * t + 32]
        if len(d) < 32:
            break
        for y in range(8):
            for x in range(8):
                b = d[y * 4 + x // 2]
                rows[(t // W) * 8 + y][(t % W) * 8 + x] = (b >> 4) if x & 1 else (b & 15)
    if a.all_banks:
        if not a.pal:
            sys.exit('--all-banks needs --pal')
        for b in range(16):
            p = a.out.rsplit('.', 1)[0] + '_bank%d.png' % b
            png(p, W * 8, H * 8, rows, palette(a.pal, b), a.scale)
        print('wrote 16 files %s_bank0.png .. _bank15.png' % a.out.rsplit('.', 1)[0])
    else:
        png(a.out, W * 8, H * 8, rows, palette(a.pal, a.bank), a.scale)
        print('wrote %s (%d x %d px, %d tiles from 0x%X)' % (a.out, W * 8 * a.scale, H * 8 * a.scale, n, off))


if __name__ == '__main__':
    main()
