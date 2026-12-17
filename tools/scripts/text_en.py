#!/usr/bin/env python3
"""text_en.py - keep the game's English text OUT of the repository, and put it back locally.

  python3 text_en.py strip        remove every EN> line, and every block without a translation, from data/text/**/*.txt
                                  (do this before `git commit`; only the offsets and your VI> lines stay)
  python3 text_en.py fill         read baserom.gba, put the English back under every block, and add blocks for all
                                  strings that are not in data/text/ yet (empty VI>) so they can be translated
Options: --text data/text  --rom baserom.gba   (fill also needs text_dump.py in the same folder)

The build (make / vitext) reads only the "### id | @0x... " line and the VI> lines, so the ROM comes out the same
whether the EN> lines are there or not.
"""
import argparse, glob, json, os, re, subprocess, sys, tempfile

HDR = re.compile(r'^### (\d+) \| @0x([0-9A-Fa-f]+)')


def files(root):
    return sorted(glob.glob(os.path.join(root, '**', '*.txt'), recursive=True))


def load(path):
    head, blocks, cur = [], [], None
    for ln in open(path, encoding='utf-8').read().split('\n'):
        m = HDR.match(ln)
        if m:
            cur = {'hdr': ln, 'id': int(m.group(1)), 'off': int(m.group(2), 16), 'vi': [], 'other': []}
            blocks.append(cur)
        elif cur is None:
            head.append(ln)
        elif ln.startswith('EN>'):
            pass
        elif ln.startswith('VI>'):
            cur['vi'].append(ln)
        elif ln.strip():
            cur['other'].append(ln)          # anything else the translator wrote (notes) is kept
    return head, blocks


def save(path, head, blocks, en):
    out = list(head)
    while out and out[-1] == '':
        out.pop()
    if out:
        out.append('')
    for b in blocks:
        out.append(b['hdr'])
        if en is not None and b['off'] in en:
            out += ['EN> ' + x for x in en[b['off']].split('\n')]
        out += b['other'] + (b['vi'] or ['VI>'])
        out.append('')
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    open(path, 'w', encoding='utf-8').write('\n'.join(out).rstrip('\n') + '\n')


def translated(b):
    return any(x[3:].strip() for x in b['vi'])


def cmd_strip(a):
    kept = dropped = 0
    for p in files(a.text):
        head, blocks = load(p)
        keep = [b for b in blocks if translated(b)]
        kept += len(keep); dropped += len(blocks) - len(keep)
        if not keep and os.path.basename(p) in ('strings.txt',) :
            os.remove(p); print('removed empty', p); continue
        save(p, head, keep, None)
    print('strip: %d translated blocks kept, %d untranslated blocks dropped' % (kept, dropped))


def cmd_fill(a):
    here = os.path.dirname(os.path.abspath(__file__))
    dump = os.path.join(here, 'text_dump.py')
    if not os.path.exists(dump):
        sys.exit('text_dump.py must be next to text_en.py')
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, dump, '--rom', a.rom, '--out', tmp], check=True, stdout=subprocess.DEVNULL)
        meta = json.load(open(os.path.join(tmp, 'strings.json')))
    en = {m['offset']: m['en'] for m in meta}
    known, maxid = set(), 0
    for p in files(a.text):
        head, blocks = load(p)
        known |= {b['off'] for b in blocks}
        maxid = max([maxid] + [b['id'] for b in blocks])
        save(p, head, blocks, en)
    new = [m for m in meta if m['offset'] not in known]
    if new:
        path = os.path.join(a.text, 'strings.txt')
        head, blocks = load(path) if os.path.exists(path) else (['# Strings not placed in another file yet. Write the translation on the VI> lines.'], [])
        for m in new:
            maxid += 1                      # the dump's own numbers shift when strings are added: number new blocks after the highest one in use
            blocks.append({'hdr': '### %04d | @0x%X | refs %d | len %d' % (maxid, m['offset'], len(m['refs']), m['len']),
                           'id': maxid, 'off': m['offset'], 'vi': [], 'other': []})
        save(path, head, blocks, en)
    print('fill: English added to the existing blocks, %d new blocks written to %s/strings.txt' % (len(new), a.text))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['strip', 'fill'])
    ap.add_argument('--text', default='data/text')
    ap.add_argument('--rom', default='baserom.gba')
    a = ap.parse_args()
    (cmd_strip if a.cmd == 'strip' else cmd_fill)(a)


if __name__ == '__main__':
    main()
