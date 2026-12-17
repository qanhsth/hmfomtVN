#!/usr/bin/env python3
"""text_build.py - put the VI> translations from data/text/**/*.txt into a copy of the built ROM.

  python3 text_build.py --selftest            check the format rules on your ROM (nothing is written)
  python3 text_build.py                       fomt.gba + data/text/ -> fomt_vi.gba
  options: --rom fomt.gba  --out fomt_vi.gba  --text text  --charmap data/font16/vi_wide_charmap.json  --width 0

Dialogue lives in RIFF files (RIFF, SCR script chunk, STR text chunk).  A STR chunk is
  'STR ' size count  count*u32 offsets (from the end of the table)  strings (00 terminated).
Only the STR chunk is rebuilt; if the new RIFF is not longer than the old one it is written in place,
otherwise it is appended at the end of the ROM (made 16 MB) and every pointer to it is patched.
Strings you leave with an empty VI> keep their English text.  Run it after `make`; fomt.gba is not touched.
"""
import argparse, glob, json, os, re, struct, sys
from array import array

def u32(d, o): return struct.unpack_from('<I', d, o)[0]

TAGS = {'wait': 0x05, 'page': 0x0C, 'name': 0xFF, 'tab': 0x09}
EXTRA = {'’': b'\x81\x66', '…': b'\x81\x63', '·': b'\x81\x45'}
TAG_RE = re.compile(r'\{\{|\}\}|\{([A-Za-z]+)\}|\{([0-9A-Fa-f]{2})(?: ([0-9A-Fa-f]{2}))?\}')

def load_blocks(root):
    out = {}
    for path in sorted(glob.glob(os.path.join(root, '**', '*.txt'), recursive=True)):
        cur = None
        for ln in open(path, encoding='utf-8').read().split('\n'):
            m = re.match(r'^### (\d+) \| @0x([0-9A-Fa-f]+)', ln)
            if m:
                cur = {'id': int(m.group(1)), 'off': int(m.group(2), 16), 'vi': [], 'file': path}
                out.setdefault(cur['off'], []).append(cur)
            elif cur is not None and ln.startswith('VI>'):
                t = ln[3:]
                cur['vi'].append(t[1:] if t.startswith(' ') else t)
    res = {}
    for o, lst in out.items():
        full = [b for b in lst if any(x.strip() for x in b['vi'])]
        if len(full) > 1 and len({tuple(b['vi']) for b in full}) > 1:
            print('warning: @0x%X translated in %d files, using %s' % (o, len(full), full[-1]['file']))
        if full: res[o] = full[-1]
    return res

class Enc:
    def __init__(self, charmap, width):
        self.map = {}
        try:
            for ch, code in json.load(open(charmap))['codes'].items():
                self.map[ch] = bytes([int(code, 16)])
        except Exception as e:
            sys.exit('cannot read charmap %s (%s)' % (charmap, e))
        self.width = width
    def encode(self, text):
        out, bad, pos, wmax, cur = bytearray(), set(), 0, 0, 0
        def put(b, w):
            nonlocal cur, wmax
            out.extend(b); cur += w; wmax = max(wmax, cur)
        while pos < len(text):
            m = TAG_RE.match(text, pos)
            if m:
                pos = m.end(); g = m.group(0)
                if g == '{{': put(b'{', 1)
                elif g == '}}': put(b'}', 1)
                elif m.group(1):
                    if m.group(1) not in TAGS: bad.add(g)
                    else:
                        out.append(TAGS[m.group(1)]); cur += 6 if m.group(1) == 'name' else 0
                else:
                    put(bytes(int(x, 16) for x in (m.group(2), m.group(3)) if x), 1 if not m.group(3) else 2)
                continue
            ch = text[pos]; pos += 1
            if ch == '\n': out.extend(b'\r\n'); cur = 0
            elif ch in self.map: put(self.map[ch], 1)
            elif ch in EXTRA: put(EXTRA[ch], 2)
            elif 0x20 <= ord(ch) < 0x7F: put(bytes([ord(ch)]), 1)
            else: bad.add(ch)
        return bytes(out), bad, wmax

def parse_riffs(d):
    starts, p = [], d.find(b'RIFF', 0x2A0000)
    while p >= 0:
        if p % 4 == 0 and d[p + 8:p + 12] == b'SCR ' and 0 < u32(d, p + 4) < 0x20000: starts.append(p)
        p = d.find(b'RIFF', p + 1)
    info = {}
    for r in starts:
        S = u32(d, r + 4); q = d.find(b'STR ', r + 8, r + S + 16)
        while q >= 0 and q % 4: q = d.find(b'STR ', q + 1, r + S + 16)
        if q < 0: info[r] = None; continue
        sz, c = u32(d, q + 4), u32(d, q + 8)
        if sz < 4 + 4 * c or c > 4096: info[r] = None; continue
        info[r] = {'r': r, 'S': S, 'q': q, 'sz': sz, 'c': c, 'end': q + 8 + sz,
                   'area': q + 12 + 4 * c, 'ent': [u32(d, q + 12 + 4 * i) for i in range(c)]}
    return starts, info

def segments(d, i):
    area, aend = i['area'], i['end']
    cuts = sorted(set(i['ent']) | {0}); cuts = [x for x in cuts if area + x < aend]
    return [(x, (cuts[k + 1] if k + 1 < len(cuts) else aend - area)) for k, x in enumerate(cuts)]

def rebuild(d, i, trans, enc, errs):
    """returns (new RIFF bytes, number of strings translated) or None if nothing changed"""
    area, hits, newarea, newpos = i['area'], 0, bytearray(), {}
    for a, b in segments(d, i):
        orig = bytes(d[area + a:area + b]); blk = trans.get(area + a)
        newpos[a] = len(newarea)
        if blk is None:
            newarea += orig; continue
        data, bad, wmax = enc.encode('\n'.join(blk['vi']))
        if bad:
            errs.append('id %04d @0x%X: no glyph for %s' % (blk['id'], blk['off'], ' '.join(sorted(bad))))
            newarea += orig; continue
        if enc.width and wmax > enc.width:
            errs.append('id %04d @0x%X: line of %d > %d (still inserted)' % (blk['id'], blk['off'], wmax, enc.width))
        z = orig.find(b'\0'); z = len(orig) if z < 0 else z
        newarea += data + b'\0' + orig[z + 1:]; hits += 1
    if not hits: return None
    delta = len(newarea) - (i['end'] - area)
    table = b''.join(struct.pack('<I', newpos.get(e, 0)) for e in i['ent'])
    strc = b'STR ' + struct.pack('<II', i['sz'] + delta, i['c']) + table + bytes(newarea)
    head = bytearray(d[i['r']:i['q']]); head[4:8] = struct.pack('<I', i['S'] + delta)
    out = bytes(head) + strc
    return out + b'\0' * (-len(out) % 4), hits

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rom', default='fomt.gba'); ap.add_argument('--out', default='fomt_vi.gba')
    ap.add_argument('--text', default='data/text'); ap.add_argument('--charmap', default='data/font16/vi_wide_charmap.json')
    ap.add_argument('--width', type=int, default=0); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    d = bytearray(open(a.rom, 'rb').read())
    starts, info = parse_riffs(d)
    good = {r: i for r, i in info.items() if i}
    words = array('I'); words.frombytes(bytes(d[:len(d) // 4 * 4]))
    where = {}
    want = {0x8000000 + r for r in good}
    for k, v in enumerate(words):
        if v in want: where.setdefault(v - 0x8000000, []).append(k * 4)
    if a.selftest:
        A = sum(1 for i in good.values() if i['S'] == i['end'] - i['r'])
        B = sum(1 for i in good.values() if i['S'] == i['end'] - i['r'] - 8)
        same = bad = 0
        for i in good.values():
            ok = 4 + 4 * i['c'] + (i['end'] - i['area']) == i['sz']
            segs = segments(d, i)
            ok = ok and sum(b - a for a, b in segs) == i['end'] - i['area'] and sorted(set(i['ent'])) == sorted(set(i['ent']) & {a for a, _ in segs})
            same += ok; bad += not ok
        pad = sum(1 for i in good.values() if d[i['end']:(i['end'] + 3) & ~3] == b'\0' * (-i['end'] % 4))
        print('RIFF files: %d, with a STR chunk: %d' % (len(starts), len(good)))
        print('RIFF size field = STR end - RIFF start: %d,  minus 8: %d' % (A, B))
        print('STR size = 4+4*count+strings and offsets are segment starts: %d ok, %d not' % (same, bad))
        print('STR padded with zeros up to 4 bytes: %d' % pad)
        print('RIFFs with a pointer somewhere in the ROM: %d, with none: %d, with several: %d' % (
            sum(1 for r in good if where.get(r)), sum(1 for r in good if not where.get(r)), sum(1 for r in good if len(where.get(r, [])) > 1)))
        print('  pointer words live at: ' + ' '.join('0x%X' % w for r in list(good)[:6] for w in where.get(r, [])))
        nz = [r for r in good if not where.get(r)][:8]
        print('  first RIFFs without pointer: ' + ' '.join('0x%X' % r for r in nz))
        print('ROM size 0x%X' % len(d))
        return
    trans = load_blocks(a.text)
    nfiles = len(glob.glob(os.path.join(a.text, '**', '*.txt'), recursive=True))
    print('read %d text file(s) in %s/, %d block(s) with a non-empty VI> line' % (nfiles, a.text, len(trans)))
    enc = Enc(a.charmap, a.width)
    errs, nin, nout, nskip, ns, new = [], 0, 0, 0, 0, bytearray()
    base = (len(d) + 3) & ~3; patches = []
    for r, i in sorted(good.items()):
        res = rebuild(d, i, trans, enc, errs)
        if not res: continue
        data, hits = res; cap = ((i['end'] + 3) & ~3) - r
        if len(data) <= cap:
            d[r:r + len(data)] = data; d[r + len(data):r + cap] = b'\0' * (cap - len(data)); nin += 1; ns += hits
        elif where.get(r):
            pos = base + len(new); new += data
            patches += [(w, 0x8000000 + pos) for w in where[r]]; nout += 1; ns += hits
        else:
            nskip += 1; errs.append('RIFF @0x%X grows (%d > %d) and nothing points to it: kept in English' % (r, len(data), cap))
    for w, v in patches: d[w:w + 4] = struct.pack('<I', v)
    d += b'\xff' * (base - len(d)) + new
    size = 1 << 23
    while size < len(d): size <<= 1
    d += b'\xff' * (size - len(d))
    open(a.out, 'wb').write(d)
    print('strings translated: %d   RIFF in place: %d, moved to the end: %d (%d pointers patched), skipped: %d' % (ns, nin, nout, len(patches), nskip))
    print('translated blocks not found at a string start: %d' % (len(trans) - ns if len(trans) > ns else 0))
    print('ROM size 0x%X written to %s' % (len(d), a.out))
    for e in errs[:40]: print('  ' + e)
    if len(errs) > 40: print('  ... %d more' % (len(errs) - 40))

if __name__ == '__main__':
    main()
