# Keyboard and Font Guide (the easy version)

Think of the game like a toy box. Letters are tiny pictures. The keyboard is a list of letters. This page tells you which box to open.

---

## 1. The letters (the font)

**What it is:** every letter is a tiny picture (a little grid of dots).

**Where to change it**

| I want to... | Open this |
|---|---|
| Change how a letter looks | `graphics/fonts/latin.png` (small letters) or `graphics/fonts/latin_wide.png` (wide letters, used by Vietnamese) |
| Add or change which Vietnamese letters exist | `vi16.json` |
| Make the font files again | run `python3 vi16.py build --out data/font16 --png graphics/fonts/latin.png --wide-png graphics/fonts/latin_wide.png` |
| Turn a word into game codes | `python3 vi16.py encode "Việt"` |

**Very important after you rebuild the font:**

```
touch asm/data/font16.s
make
```

If you forget `touch`, the game keeps the old letters and nothing changes.
Also, `make compare` will say FAILED now. That is normal, because we changed the game on purpose. Use `make`, then open `fomt.gba`.

**Sizes (never change these by accident):**
- a small letter = exactly 16 bytes, a wide letter = exactly 32 bytes
- a letter cell is 16 rows tall. Rows 0-2 are empty, the letter sits on rows 3-12, tails go on rows 13-14, row 15 is empty

**Files the font lives in (don't hand-edit):** `data/font16/*.bin`, `asm/data/font16.s`, `fomt.lds`, `asm/font16_*.inc`, `asm/font16_icon.s`. The lookup code is `func_080D0D28` in `asm/code_809E804.s`.

---

## 2. The keyboard on the name screen

**What it is:** a long list of letters in the ROM. Each row is 31 bytes: 15 cells (a letter then a space) and a stop mark.

- The list: `gUnk_080E89B6` in `asm/data/data_080E8610.s` (558 bytes = **3 pages**, 6 rows each)
- Page 0 = the English keyboard. Pages 1 and 2 = the wide letters you saw.
- To make a Vietnamese page: fill page 1 (and 2) with rows of 15 two-byte letters each (30 bytes + stop mark). Keep the total at 558 bytes.

**The buttons**
- The hidden left button is on the bottom row, in the empty spot left of "End".
- Pressing A on it goes to the next page. After the last page it comes back to page 0.
- The "right" button (go back one page) cannot be reached. You don't need it.
- Where the code is: cursor moves in `asm/new_game.s` (search `.Lrow6_toggle`), pressing A on the bottom row in the code around `.L08006D34`.

---

## 3. The name the player types

- While typing: 12 slots, one byte each, in `asm/new_game.s` (`func_08006B90` adds a letter, `func_08006C28` deletes, `func_08006C60` cleans up).
- When saved, each letter becomes a number from this list: `gUnk_08100A36` (98 letters). `func_08094994` turns text into numbers, `func_08094A00` turns numbers back into text.
- A Vietnamese letter is 2 bytes, so a name can hold about 6 of them.

---

## 4. The golden rules

1. **Never make the code longer.** If you add a line, take a line away. Some data points at code by raw address, and a longer file moves things and breaks the game.
2. When you change a font file, always run `touch asm/data/font16.s` before `make`.
3. Change one small thing, build, test, then move on.
4. If the game crashes, look at the last thing you changed first.

---

## 5. Where everything is (cheat sheet)

| Thing | Place |
|---|---|
| Font picture files | `graphics/fonts/*.png` |
| Font settings | `vi16.json`, `vi16.py` |
| Built font data | `data/font16/` |
| Keyboard letters | `gUnk_080E89B6` (`asm/data/data_080E8610.s`) |
| Cursor, buttons, pages | `asm/new_game.s` |
| "End" word on the bottom row | ROM text near offset `0xE8C10` |
| Saved name letter list | `gUnk_08100A36` (`asm/data/data_080F9EB8.s`) |
| Letter drawing code | `asm/code_iwram.s`, `asm/code_809E804.s` |
