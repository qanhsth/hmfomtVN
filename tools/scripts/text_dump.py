#!/usr/bin/env python3
"""text_dump.py - pull the English text out of baserom.gba into one editable file.

  python3 text_dump.py                      -> data/text/strings.txt  (+ strings.json, report.txt there)

How it finds the text: every 4-byte word in the ROM that points into the text areas is a reference; the
place it points to is a string (it is read up to the 00 that ends it).  Real-looking sentences that nothing
points to are listed too (marked "no refs").  Nothing in the ROM is changed.

File format (data/text/strings.txt), one block per string, blocks separated by a blank line:

  ### 0123 | @0x2AE372 | refs 2 | len 87
  EN> Hello, {name}!
  EN> Did you come to shop?{wait}
  VI>

* @0x... is the string's position in the ROM; it is the key, so blocks can be moved to any file under data/text/ (see text_move.py).
* Each EN> line is one line of the box (a CR LF pair in the ROM).  Write your translation on VI> lines in the same way.
* An empty VI> means "not translated yet" (the English is kept).
* Tags:  {wait}=05  {page}=0C  {name}=FF  {tab}=09   {XX}= any other single byte (hex)   {81 66}= a two-byte symbol
  (the legend at the top of the file shows what the common two-byte symbols look like).
"""
import argparse, json, os, re, struct, sys
from collections import defaultdict

RANGES = [(0xE0000, 0x120000), (0x2A0000, 0x4F0000)]
TAGS = {0x05: 'wait', 0x0C: 'page', 0xFF: 'name', 0x09: 'tab'}
LEAD = set(range(0x81, 0xA0))


def decode(b):
    """bytes -> text with tags; returns None if it does not look like text."""
    out, i = [], 0
    while i < len(b):
        c = b[i]
        if c == 0x0D and i + 1 < len(b) and b[i + 1] == 0x0A:
            out.append('\n'); i += 2; continue
        if 0x20 <= c < 0x7F:
            ch = chr(c)
            out.append('{{' if ch == '{' else '}}' if ch == '}' else ch)   # literal braces are doubled
        elif c in TAGS:
            out.append('{%s}' % TAGS[c])
        elif c in (0x81, 0x82) and i + 1 < len(b) and 0x40 <= b[i + 1] <= 0xFC and b[i + 1] != 0x7F:
            out.append('{%02X %02X}' % (c, b[i + 1])); i += 2; continue
        else:
            out.append('{%02X}' % c)
        i += 1
    return ''.join(out)


def texty(b):
    if len(b) < 2:
        return False
    good = sum(1 for c in b if 0x20 <= c < 0x7F or c in (0x0A, 0x0D, 0x05, 0x0C, 0xFF, 0x09))
    letters = sum(1 for c in b if 0x41 <= c <= 0x5A or 0x61 <= c <= 0x7A)
    return good >= 0.8 * len(b) and letters >= 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rom', default='baserom.gba')
    ap.add_argument('--out', default='data/text')
    ap.add_argument('--range', action='append', help='extra text area as START-END in hex (adds to the built-in two)')
    a = ap.parse_args()
    ranges = list(RANGES)
    for r in a.range or []:
        s, e = r.split('-'); ranges.append((int(s, 16), int(e, 16)))
    d = open(a.rom, 'rb').read()
    inr = lambda o: any(s <= o < e for s, e in ranges)
    # 1. all references: aligned words that point into a text area
    refs = defaultdict(list)
    p = d.find(b'\x08', 3)                 # also words that are NOT 4-byte aligned (script bytes can hold them)
    while p >= 0:
        o = p - 3
        v = struct.unpack_from('<I', d, o)[0]
        if v < 0x08000000 + len(d) and inr(v - 0x08000000):
            refs[v - 0x08000000].append(o)
        p = d.find(b'\x08', p + 1)
    # 2. strings that are pointed to
    found = {}
    for t in sorted(refs):
        end = d.find(b'\x00', t, t + 4096)
        if end < 0 or end == t:
            continue
        seg = d[t:end]
        if texty(seg):
            found[t] = seg
    # 3. real sentences nothing points to
    sent = re.compile(rb"[A-Za-z']{2,} [A-Za-z']{2,} [A-Za-z']{2,}")
    for s, e in ranges:
        off = s
        while off < e:
            end = d.find(b'\x00', off, e)
            end = e if end < 0 else end
            seg = d[off:end]
            if len(seg) >= 12 and off not in found and sent.search(seg) and texty(seg):
                inside = any(t < off < t + len(found[t]) for t in found if t <= off and off - t < 4096)
                if not inside:
                    found[off] = seg
            off = end + 1
    # 3b. every string of every script string table (RIFF/SCR/STR).  The heuristics above miss short lines
    #     and lines such as "What? You say" (question mark), but the game reads all of them by index.
    nstr = 0
    for p in range(0x2A0000, len(d) - 12, 4):
        if d[p:p + 4] != b'RIFF' or d[p + 8:p + 12] != b'SCR ':
            continue
        S = struct.unpack_from('<I', d, p + 4)[0]
        if not S or S >= 0x20000:
            continue
        q = next((x for x in range(p + 8, min(p + S + 16, len(d) - 12), 4) if d[x:x + 4] == b'STR '), 0)
        if not q:
            continue
        sz, c = struct.unpack_from('<II', d, q + 4)
        if sz < 4 + 4 * c or c > 4096:
            continue
        area, end = q + 12 + 4 * c, q + 8 + sz
        cuts = {0} | set(struct.unpack_from('<%dI' % c, d, q + 12))
        for x in sorted(cuts):
            t = area + x
            if t >= end or t in found:
                continue
            e = d.find(b'\x00', t, end)
            e = end if e < 0 else e
            if e > t and not any(u < t < u + len(found[u]) for u in found if u <= t and t - u < 4096):
                found[t] = d[t:e]
                nstr += 1
    if nstr:
        print('script string tables: %d strings added that the sentence search had missed' % nstr)
    # 4. tails: a pointer into the middle of another string
    order = sorted(found)
    items, aliases, prev_end = [], {}, -1
    for t in order:
        if t < prev_end:
            aliases[t] = None
            continue
        prev_end = t + len(found[t]) + 1
        items.append(t)
    for t in list(aliases):
        base = max(x for x in items if x < t)
        aliases[t] = base
    os.makedirs(a.out, exist_ok=True)
    meta, lines = [], []
    legend = {}
    for n, t in enumerate(items, 1):
        seg = found[t]
        pad = 0
        while d[t + len(seg) + 1 + pad:t + len(seg) + 2 + pad] == b'\x00' and pad < 3:
            pad += 1
        text = decode(seg)
        for m in re.finditer(rb'[\x81\x82][\x40-\x7e\x80-\xfc]', seg):
            try:
                legend[m.group().hex(' ').upper()] = m.group().decode('cp932')
            except Exception:
                pass
        rs = refs.get(t, [])
        tails = [x for x, b in aliases.items() if b == t]
        meta.append({'id': n, 'offset': t, 'len': len(seg), 'pad': pad, 'refs': rs, 'tails': tails,
                     'en': text, 'vi': ''})
        lines.append('### %04d | @0x%X | refs %d | len %d%s' % (n, t, len(rs), len(seg), (' | tails %d' % len(tails)) if tails else ''))
        for ln in text.split('\n'):
            lines.append('EN> ' + ln)
        lines.append('VI>')
        lines.append('')
    top = ['# English text of the game. Write the translation on the VI> lines. See text_dump.py for the format.',
           '# Two-byte symbols seen: ' + '  '.join('{%s}=%s' % (k, v) for k, v in sorted(legend.items(), key=lambda kv: kv[0])[:40]),
           '']
    open(os.path.join(a.out, 'strings.txt'), 'w', encoding='utf-8').write('\n'.join(top + lines))
    json.dump(meta, open(os.path.join(a.out, 'strings.json'), 'w'), indent=0)
    # report
    cnt_ref = sum(1 for m in meta if m['refs'])
    sizes = sum(m['len'] + 1 for m in meta)
    rep = ['strings: %d  (pointed to: %d, no refs: %d)  aliases/tails: %d' % (len(meta), cnt_ref, len(meta) - cnt_ref, len(aliases)),
           'total bytes (with terminators): %d' % sizes,
           'strings with more than one reference: %d' % sum(1 for m in meta if len(m['refs']) > 1)]
    for s, e in ranges:
        sub = [m for m in meta if s <= m['offset'] < e]
        rep.append('  0x%X-0x%X: %d strings, %d bytes' % (s, e, len(sub), sum(m['len'] + 1 for m in sub)))
    refoff = [r for m in meta for r in m['refs']]
    rep.append('references that are not 4-byte aligned: %d' % sum(1 for r in refoff if r % 4))
    rep.append('reference words located in: 0-0xE0000 (code area): %d, 0xE0000-0x13B288 (asm data): %d, 0x13B288+ (big blob): %d' % (
        sum(1 for r in refoff if r < 0xE0000), sum(1 for r in refoff if 0xE0000 <= r < 0x13B288), sum(1 for r in refoff if r >= 0x13B288)))
    open(os.path.join(a.out, 'report.txt'), 'w').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
