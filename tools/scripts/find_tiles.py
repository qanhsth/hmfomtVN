#!/usr/bin/env python3
"""find_tiles.py - find where the graphics shown on screen are stored in the ROM.

  python3 find_tiles.py vram_dump.bin [--rom baserom.gba] [--vram-base 0x06010000]

vram_dump.bin = a dump of video memory taken while the screen is showing (mGBA: Tools > View memory, region
"Video RAM" / 0x06010000, select all, "Save selection").  Every non-empty 8x8 tile (32 bytes, 4bpp) of the dump is
looked up in the ROM; tiles that sit one after another in the ROM are reported as one run.
Only data that is stored UNCOMPRESSED can be found this way (compressed graphics are not found).
"""
import argparse, sys

ap = argparse.ArgumentParser()
ap.add_argument('dump'); ap.add_argument('--rom', default='baserom.gba')
ap.add_argument('--vram-base', default='0x06010000')
ap.add_argument('--max', type=int, default=6, help='stop looking after this many matches per tile')
a = ap.parse_args()
rom = open(a.rom, 'rb').read(); dump = open(a.dump, 'rb').read()
base = int(a.vram_base, 0)
n = len(dump) // 32
hits = {}
for t in range(n):
    tile = dump[t * 32:(t + 1) * 32]
    if not any(tile):
        continue
    offs, p = [], rom.find(tile)
    while p >= 0 and len(offs) < a.max:
        offs.append(p); p = rom.find(tile, p + 1)
    hits[t] = offs
print('%d non-empty tiles in the dump, %d found in the ROM' % (sum(1 for t in range(n) if any(dump[t * 32:(t + 1) * 32])), sum(1 for v in hits.values() if v)))
runs, used = [], set()
for t in sorted(hits):
    for o in hits[t]:
        if (t, o) in used:
            continue
        k = 1
        while (t + k) in hits and (o + 32 * k) in hits[t + k]:
            used.add((t + k, o + 32 * k)); k += 1
        used.add((t, o))
        if k >= 3:
            runs.append((t, k, o))
runs.sort()
print('\nruns of 3 or more tiles that are consecutive in the ROM:')
print('  tile#  (VRAM addr)    tiles   ROM offset   GBA address   grep label')
for t, k, o in runs:
    print('  %4d  0x%08X  %5d   0x%06X     0x%08X   gUnk_%08X' % (t, base + 32 * t, k, o, 0x08000000 + o, 0x08000000 + o))
lone = [t for t, v in hits.items() if not v]
if lone:
    print('\n%d tiles were not found at all (compressed, or changed by the game); first ones: %s' % (len(lone), lone[:20]))
