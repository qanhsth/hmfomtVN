#!/usr/bin/env python3
"""text_move.py - move strings into another file (so you can keep scenes apart).

  python3 tools/scripts/text_move.py data/text/events/first.txt 6516              move block ### 6516
  python3 tools/scripts/text_move.py data/text/events/first.txt 6516-6530 6540    ranges and several ids
  python3 tools/scripts/text_move.py data/text/events/first.txt @0x379FC8         by ROM position
  python3 tools/scripts/text_move.py data/text/events/first.txt @0x379FC8-0x37A400  every string in a ROM range

The block is REMOVED from the file it was in and added to the target (the target is created if needed).  Every block is
identified by its @0x... position, so it does not matter which file under data/text/ it lives in: the build reads them all.
Do not run text_dump.py again over a file you already edited (it would overwrite it); use a different --out folder."""
import glob, os, re, sys

HDR = re.compile(r'^### (\d+) \| @0x([0-9A-Fa-f]+)')


def load(path):
    lines = open(path, encoding='utf-8').read().split('\n')
    head, blocks, cur = [], [], None
    for ln in lines:
        if ln.startswith('### '):
            m = HDR.match(ln)
            cur = {'id': int(m.group(1)), 'off': int(m.group(2), 16), 'lines': [ln]}
            blocks.append(cur)
        elif cur is None:
            head.append(ln)
        else:
            cur['lines'].append(ln)
    return head, blocks


def save(path, head, blocks):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    out = list(head)
    for b in blocks:
        ls = list(b['lines'])
        while ls and ls[-1] == '':
            ls.pop()
        out += ls + ['']
    open(path, 'w', encoding='utf-8').write('\n'.join(out).rstrip('\n') + '\n')


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    target, sels = sys.argv[1], sys.argv[2:]
    ids, spans = set(), []
    for s in sels:
        if s.startswith('@'):
            a, _, b = s[1:].partition('-')
            lo = int(a, 16); hi = int(b, 16) if b else lo
            spans.append((lo, hi))
        else:
            a, _, b = s.partition('-')
            ids.update(range(int(a), int(b or a) + 1))
    files = [f for f in glob.glob('data/text/**/*.txt', recursive=True)]
    moved = []
    for f in files:
        if os.path.abspath(f) == os.path.abspath(target):
            continue
        head, blocks = load(f)
        keep = []
        for b in blocks:
            if b['id'] in ids or any(lo <= b['off'] <= hi for lo, hi in spans):
                moved.append(b)
            else:
                keep.append(b)
        if len(keep) != len(blocks):
            save(f, head, keep)
    if not moved:
        sys.exit('nothing matched')
    if os.path.exists(target):
        head, blocks = load(target)
    else:
        head, blocks = ['# strings moved here with text_move.py', ''], []
    have = {b['off'] for b in blocks}
    blocks += [b for b in sorted(moved, key=lambda b: b['off']) if b['off'] not in have]
    blocks.sort(key=lambda b: b['off'])
    save(target, head, blocks)
    print('moved %d string(s) to %s' % (len(moved), target))


if __name__ == '__main__':
    main()
