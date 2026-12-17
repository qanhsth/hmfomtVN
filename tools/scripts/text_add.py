#!/usr/bin/env python3
"""text_add.py - find a string in the ROM by its English text, and add a block for it to data/text.

  python3 text_add.py "Mini-Game Records" "Income/Expenses" "Lowest Level in Mine" "Spring"
        lists every place the text occurs: address, length, how many pointers point at it, and whether data/text
        already has a block for it
  python3 text_add.py --add "Mini-Game Records" "Income/Expenses"
        also appends an empty block (VI> to fill in) for each match that has no block yet, to data/text/strings.txt

If the text is not found as normal text it is searched as 16-bit text (every letter followed by 00).
Those blocks get "| u16" in the header and cannot be longer than their len (the number of letters).

Options: --rom baserom.gba  --text data/text  --add  --to FILE  --exact  --wide (only strings that are exactly the text)

Tags in the output are the same as in data/text ({20} etc.).  A string with no pointers can only be translated in place
(not longer than the original): vitext reports it if it does not fit.
"""
import argparse, glob, os, re, struct, sys

TAGS = {0x05: 'wait', 0x0C: 'page', 0xFF: 'name', 0x09: 'tab'}
HDR = re.compile(r'^### (\d+) \| @0x([0-9A-Fa-f]+)')


def decode(b):
    out, i = [], 0
    while i < len(b):
        c = b[i]
        if c == 0x0D and i + 1 < len(b) and b[i + 1] == 0x0A:
            out.append('\n'); i += 2; continue
        if 0x20 <= c < 0x7F:
            ch = chr(c)
            out.append('{{' if ch == '{' else '}}' if ch == '}' else ch)
        elif c in TAGS:
            out.append('{%s}' % TAGS[c])
        elif c in (0x81, 0x82) and i + 1 < len(b) and 0x40 <= b[i + 1] <= 0xFC and b[i + 1] != 0x7F:
            out.append('{%02X %02X}' % (c, b[i + 1])); i += 2; continue
        else:
            out.append('{%02X}' % c)
        i += 1
    return ''.join(out)


def known(root):
    offs, maxid = {}, 0
    for p in glob.glob(os.path.join(root, '**', '*.txt'), recursive=True):
        for ln in open(p, encoding='utf-8'):
            m = HDR.match(ln)
            if m:
                offs[int(m.group(2), 16)] = p
                maxid = max(maxid, int(m.group(1)))
    return offs, maxid


def pointers(d, off):
    pat = struct.pack('<I', 0x8000000 + off)
    out, q = [], d.find(pat)
    while q >= 0:
        if q % 4 == 0: out.append(q)
        q = d.find(pat, q + 1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('queries', nargs='+')
    ap.add_argument('--rom', default='baserom.gba'); ap.add_argument('--text', default='data/text')
    ap.add_argument('--add', action='store_true', help='append an empty block for every match that is not in data/text yet')
    ap.add_argument('--to', default='', help='file for --add (default: <text>/strings.txt)')
    ap.add_argument('--exact', action='store_true')
    ap.add_argument('--wide', action='store_true', help='also search 16-bit text when the 8-bit search finds something')
    a = ap.parse_args()
    d = open(a.rom, 'rb').read()
    offs, maxid = known(a.text)
    new, wnew = [], []
    for q in a.queries:
        qb = q.encode('latin-1')
        print('== "%s"' % q)
        p, n = d.find(qb), 0
        while p >= 0 and n < 30:
            s = p
            while s > 0 and d[s - 1] != 0 and p - s < 200: s -= 1
            e = d.find(b'\0', p)
            if e < 0: e = len(d)
            if not (a.exact and (s != p or e - s != len(qb))):
                ptrs = pointers(d, s)
                have = offs.get(s)
                print('  @0x%X  len %d  pointers %d  %s  %r' % (s, e - s, len(ptrs), 'IN ' + os.path.relpath(have) if have else 'not in data/text', decode(d[s:e])))
                if not have and s not in [x[0] for x in new]: new.append((s, e - s, len(ptrs)))
                n += 1
            p = d.find(qb, e)
        if n == 0 or a.wide:
            wq = b''.join(bytes([c, 0]) for c in qb)
            p, wn = d.find(wq), 0
            while p >= 0 and wn < 30:
                s = p
                while s >= 2 and 0x20 <= d[s - 2] < 0x7F and d[s - 1] == 0 and p - s < 400: s -= 2
                e = p
                while e + 1 < len(d) and 0x20 <= d[e] < 0x7F and d[e + 1] == 0 and e - s < 400: e += 2
                if not (a.exact and (s != p or e - s != len(wq))):
                    slots = (e - s) // 2
                    nxt = struct.unpack_from('<H', d, e)[0] if e + 1 < len(d) else 0
                    have = offs.get(s)
                    print('  @0x%X  16-bit, %d slots, next value 0x%04X  pointers %d  %s  %r' % (s, slots, nxt, len(pointers(d, s)), 'IN ' + os.path.relpath(have) if have else 'not in data/text', ''.join(chr(d[i]) for i in range(s, e, 2))))
                    if not have and s not in [x[0] for x in wnew]: wnew.append((s, slots, len(pointers(d, s)), ''.join(chr(d[i]) for i in range(s, e, 2))))
                    wn += 1
                p = d.find(wq, e)
            if wn == 0 and n == 0: print('  not found (as 8-bit or 16-bit text): it may be split into pieces, or stored in another way')
    if a.add and (new or wnew):
        path = a.to or os.path.join(a.text, 'strings.txt')
        lines = []
        for s_, ln, rc in new:
            maxid += 1
            lines += ['### %04d | @0x%X | refs %d | len %d' % (maxid, s_, rc, ln), 'EN> ' + decode(d[s_:s_ + ln]), 'VI>', '']
        for s_, slots, rc, txt in wnew:
            maxid += 1
            lines += ['### %04d | @0x%X | refs %d | len %d | u16' % (maxid, s_, rc, slots), 'EN> ' + txt.replace('{', '{{').replace('}', '}}'), 'VI>', '']
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            if os.path.exists(path) and os.path.getsize(path): f.write('\n')
            f.write('\n'.join(lines))
        print('\nadded %d block(s) to %s: write the translation on the VI> lines (a "| u16" block cannot be longer than its len)' % (len(new) + len(wnew), path))


if __name__ == '__main__':
    main()
