# Font chữ và bàn phím

---

## 1. Chữ

**Làm sao để sửa:**

| Muốn... | Thì |
|---|---|
| Sửa hình dáng của chữ | vô `graphics/fonts/latin.png` (chữ nhỏ) với `graphics/fonts/latin_wide.png` (chữ in) |
| Thêm hoặc đổi chữ tiếng Việt | vô `vi16.json` |
| Làm lại file chứa font mới | chạy `python3 vi16.py build --out data/font16 --png graphics/fonts/latin.png --wide-png graphics/fonts/latin_wide.png` |
| Mã hoá thử một chữ tiếng Việt trong game | `python3 vi16.py encode "Việt"` |

**Lưu ý sau khi sửa font:**

```
touch asm/data/font16.s
make
```

Nếu quên `touch`, thì game sẽ giữ font cũ và không thay đổi gì hết.
Với lại, `make compare` sẽ `FAILED`. Tại vì mình sửa khá nhiều thứ trong game. Chạy `make`, rồi mở `fomt.gba` lên để test.

**Cỡ chữ (ĐỪNG ĐỔI):**
- Chữ nhỏ đúng 16 bytes, chữ in đúng 32 bytes.
- Chữ cao 16px. Chừa 0-2 trống (để bỏ dấu), chữ nằm ở dòng 3-12, dấu nặng nằm ở dòng 13-14, dòng 15 trống.

**Files chứa font (ĐỪNG SỬA TAY):** `data/font16/*.bin`, `asm/data/font16.s`, `fomt.lds`, `asm/font16_*.inc`, `asm/font16_icon.s`. Code để coi là hàm `func_080D0D28` trong file `asm/code_809E804.s`.

---

## 2. Bàn phím

**Giải thích:** hàng chữ dài trong ROM. Mỗi hàng có 31 bytes, trong đó có 15 ô (chữ với khoảng trống) với stop mark.

- DS chữ: Hàm `gUnk_080E89B6` trong file `asm/data/data_080E8610.s` (558 bytes = **3 trang**, mỗi trang 6 hàng).
- Trang đầu (Page 0) là tiếng Anh. Trang 1 là chữ nhỏ, trang 2 là chữ in.
- Để làm 1 trang có chữ tiếng Việt: điền vô trang 1 (và 2) các hàng, mỗi chữ có 2-byte, 15 ô (30 bytes + stop mark). Tổng là 558 bytes.

**Nút**
- Có 1 nút ẩn ở bên trái hàng cuối cùng, đối diện nút "End".
- Nhấn A thì sẽ qua trang kế. Hết trang kế thì quay về trang đầu (trang 0).
- Hình như có 1 nút bên phải nữa, để quay lại trang trước. Mà không cần nút này đâu.
- Code của con trỏ nằm ở trong file `asm/new_game.s` (kiếm `.Lrow6_toggle`), code của nút ẩn hàng cuối trong file `.L08006D34`.

---

## 3. Tên người chơi

- Tối đa 12 ký tự, mỗi ký tự có 1 byte, code ở trong `asm/new_game.s` (`func_08006B90` thêm ký tự, `func_08006C28` xoá, `func_08006C60` xoá hết).
- Khi lưu, chữ biến thành con số: `gUnk_08100A36` (98 chữ). `func_08094994` giúp biến chữ thành số, `func_08094A00` biến số lại thành chữ.
- 1 chữ tiếng Việt có tới 2 bytes, nhưng mình đã fix được thành 1 byte.

---

## 4. Nguyên tắc

1. **Đừng làm code dài hơn.** Nếu bạn thêm 1 dòng, thì phải bỏ 1 dòng. Có dữ liệu hướng tới địa chỉ trong game, nếu mà thêm nhiều dòng vô file quá, thì game sẽ bị *hư*.
2. Khi đổi font, nhớ chạy `touch asm/data/font16.s` trước khi `make`.
3. Đổi 1 đoạn nhỏ thôi, cũng phải build rồi test lại.
4. Nếu game bị *hư*, hãy sửa lại code đã thay đổi.

---

## 5. Chỗ chứa mấy file

| Cái | Ở |
|---|---|
| Hình có font chữ | `graphics/fonts/*.png` |
| Cài đặt Font | `vi16.json`, `vi16.py` |
| Dữ liệu font trong game | `data/font16/` |
| Chữ trong bàn phím | `gUnk_080E89B6` (`asm/data/data_080E8610.s`) |
| Con trỏ, nút, đổi trang | `asm/new_game.s` |
| Nút "End" hàng cuối | ROM text near offset `0xE8C10` |
| Chữ khi lưu game | `gUnk_08100A36` (`asm/data/data_080F9EB8.s`) |
| Code vẽ chữ trong game | `asm/code_iwram.s`, `asm/code_809E804.s` |
