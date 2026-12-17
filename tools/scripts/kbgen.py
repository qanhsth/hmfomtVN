#!/usr/bin/env python3
"""kbgen.py - build the 3-page keyboard table (558 bytes) for gUnk_080E89B6.

  page 0 = the original English page (copied from baserom.gba)
  page 1 = Vietnamese, lowercase     page 2 = Vietnamese, UPPERCASE
Each page = 6 rows of 31 bytes = 15 cells of 2 bytes + one 00 stop byte.
  plain letter cell  = letter + space       Vietnamese letter cell = its 1-byte game code + space
Run from the repo root after `vi16.py build` (it needs data/font16/vi_wide_charmap.json):
  python3 kbgen.py            -> data/font16/kb_pages.bin
"""
import json, sys, sys, os

ORDER = ("a à á ả ã ạ ă ằ ắ ẳ ẵ ặ â ầ ấ ẩ ẫ ậ b c d đ e è é ẻ ẽ ẹ ê ề ế ể ễ ệ g h "
         "i ì í ỉ ĩ ị k l m n o ò ó ỏ õ ọ ô ồ ố ổ ỗ ộ ơ ờ ớ ở ỡ ợ p q r s t "
         "u ù ú ủ ũ ụ ư ừ ứ ử ữ ự v x y ỳ ý ỷ ỹ ỵ").split()
# Plain letters left OUT of the Vietnamese pages (they are on the English page). The last row of a page can only be
# reached up to column 12, so a page holds 88 letters, not 90: 89 letters - 1 dropped = 88.
DROP = {"q"}
ORDER = [c for c in ORDER if c not in DROP]
PAGE, ROW, CELLS = 186, 31, 15

def cell(ch, codes):
    if ch == " ":
        return b"  "
    if ch.isascii():
        return ch.encode() + b" "
    c = codes[ch]                      # e.g. '80' (1 byte); like a plain letter it is followed by a space
    return bytes.fromhex(c) + b" " if len(c) == 2 else bytes.fromhex(c)

def page_bytes(chars, codes):
    cells = [cell(c, codes) for c in chars] + [b"  "] * (6 * CELLS - len(chars))
    if len(cells) != 6 * CELLS:
        sys.exit("too many letters for one page: %d" % len(chars))
    out = b""
    for r in range(6):
        out += b"".join(cells[r * CELLS:(r + 1) * CELLS]) + b"\x00"
    assert len(out) == PAGE
    return out

def main():
    rom = open("baserom.gba", "rb").read()
    import os
    cm = next((p for p in ("data/font16/vi_wide_charmap.json", "vi_wide_charmap.json") if os.path.exists(p)), None)
    if not cm:
        sys.exit("vi_wide_charmap.json not found (run vi16.py build first)")
    codes = json.load(open(cm, encoding="utf-8"))["codes"]
    page0 = rom[0xE89B6:0xE89B6 + PAGE]
    if len(ORDER) > 88:
        sys.exit("%d letters: the last row only reaches column 12, so at most 88 fit; add more letters to DROP" % len(ORDER))
    have = lambda c: c.isascii() or c in codes
    low_order = [c for c in ORDER if have(c)]
    up_order = [c.upper() for c in ORDER if have(c.upper())]
    miss = [c for c in ORDER if not have(c)] + [c.upper() for c in ORDER if not have(c.upper())]
    if miss:
        print("not on the pages (no byte): " + " ".join(miss))
    low = page_bytes(low_order, codes)
    up = page_bytes(up_order, codes)
    data = page0 + low + up
    assert len(data) == 0x22E, len(data)
    os.makedirs("data/font16", exist_ok=True)
    open("data/font16/kb_pages.bin", "wb").write(data)
    print("wrote data/font16/kb_pages.bin (%d bytes)" % len(data))
    for name, p in (("lower", low), ("UPPER", up)):
        print(name)
        for r in range(6):
            print("  ", p[r * ROW:(r + 1) * ROW].hex(" "))

main()
