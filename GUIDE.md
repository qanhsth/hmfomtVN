# Font chữ và bàn phím

---

## Mục lục

1. [Chữ](#chu)
2. [Bàn phím](#ban-phim)
3. [Tên người chơi](#ten-nguoi-choi)
4. [Dịch hội thoại](#dich-hoi-thoai)
5. [Dịch chữ menu, cửa hàng, bảng...](#dich-giao-dien)
6. [Lịch (Year, mùa, thứ)](#lich)
7. [Màn nhập sinh nhật](#sinh-nhat)
8. [Đồng hồ dưới màn hình](#dong-ho)
9. [Nguyên tắc](#nguyen-tac)
10. [Chỗ chứa mấy file](#cho-chua-file)
11. [Lỗi hay gặp](#loi-hay-gap)

---

<a id="chu"></a>
## 1. Chữ

**Làm sao để sửa:**

| Muốn... | Thì |
|---|---|
| Sửa hình dáng của chữ | vô `graphics/fonts/latin.png` (chữ nhỏ, có luôn chữ tiếng Việt) |
| Thêm hoặc đổi chữ tiếng Việt | vô `vi16.json` |
| Làm lại file chứa font mới | chạy `python3 vi16.py build --out data/font16 --png graphics/fonts/latin.png` |
| Mã hoá thử một chữ tiếng Việt trong game | `python3 vi16.py encode "Việt"` |
| Xem 1 chữ ra sao | `python3 vi16.py show Ổ` |

`latin_wide.png` (chữ in) **không còn dùng nữa**, xoá được. Nếu lệnh build của bạn còn `--wide-png ...` thì bỏ đi cho gọn (để lại cũng không sao, nó bị bỏ qua).

**Lưu ý sau khi sửa font:**

```
touch asm/data/font16.s
make
```

Nếu quên `touch`, thì game sẽ giữ font cũ và không thay đổi gì hết.
Với lại, `make compare` sẽ `FAILED`. Tại vì mình sửa khá nhiều thứ trong game. Chạy `make`, rồi mở `fomt.gba` lên để test.

**Cỡ chữ (ĐỪNG ĐỔI):**
- Chữ nhỏ đúng 16 bytes (rộng 8px), chữ in đúng 32 bytes (rộng 16px, của game gốc, mình không đụng tới).
- Chữ cao 16px. Chừa 0-2 trống (để bỏ dấu), chữ nằm ở dòng 3-12, dấu nặng nằm ở dòng 13-14, dòng 15 trống.
- Chữ hoa chỉ có 3 dòng trên (0-2) để đặt dấu, nên chữ hoa có 2 dấu (như Ổ, Ở) bị ép lại, nhìn hơi dẹt. Muốn đẹp hơn thì chỉnh `stack_gap` hoặc `overrides` trong `vi16.json`.

**Chỉnh trong `vi16.json`:**

| Khoá | Để làm gì |
|---|---|
| `upper_shift`, `mark_dx_upper`, `mark_dx`, `mark_dx_chars` | dịch dấu trái / phải / lên / xuống |
| `stack_gap` | khoảng cách giữa 2 dấu chồng nhau (chữ hoa có 2 dấu) |
| `drop`, `keep` | bỏ / giữ lại chữ nào (không đủ chỗ trong bảng mã) |
| `overrides` | vẽ tay 1 chữ: 16 dòng, mỗi dòng 16 ký tự |

**Mã chữ:** mỗi chữ tiếng Việt là **1 byte**. Vài ký tự ASCII bị mượn để làm chữ Việt (`# $ % & * + / < = > @ [ \ ] ^ ` { | } ~ _`), nên đừng viết mấy ký hiệu này trong bản dịch, chúng sẽ hiện thành chữ Việt. File `data/font16/vi_wide_charmap.json` là bảng chữ → byte. Chữ hoa có 2 dấu bị bỏ, trừ Ổ, Ở (và Ã, Â).

**Files chứa font (ĐỪNG SỬA TAY):** `data/font16/*.bin`, `asm/data/font16.s`, `fomt.lds`, `asm/font16_*.inc`, `asm/font16_icon.s`. Code để coi là hàm `func_080D0D28` trong file `asm/code_809E804.s`.

---

<a id="ban-phim"></a>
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

**Dịch nút "End" (và chữ " VN" / " EN"):**

Chữ ở hàng cuối là **1 chuỗi 23 ký tự**: nút đổi bàn phím bên trái + 16 khoảng trắng + nút "End". Nằm ở `@0xE8BFC` (hiện `VN`) và `@0xE8C14` (hiện `EN`). Nếu chỉ viết `Xong` thì nút bên trái (VN / EN) bị mất, nên phải viết đủ:

```
### ... | @0xE8BFC | ...
VI>  VN                Xong
```
- Bắt đầu bằng 1 khoảng trắng + `VN`, rồi 16 khoảng trắng, rồi `Xong`: đúng 23 ký tự (đếm cho đúng, dư 1 ký tự là chuỗi bị dời đi chỗ khác).
- Khối `@0xE8C14` làm y vậy với ` EN`.

---

<a id="ten-nguoi-choi"></a>
## 3. Tên người chơi

- Tối đa 12 ký tự, mỗi ký tự có 1 byte, code ở trong `asm/new_game.s` (`func_08006B90` thêm ký tự, `func_08006C28` xoá, `func_08006C60` xoá hết).
- Khi lưu, chữ biến thành con số: `gUnk_08100A36` (98 chữ). `func_08094994` giúp biến chữ thành số, `func_08094A00` biến số lại thành chữ.
- 1 chữ tiếng Việt có tới 2 bytes, nhưng mình đã fix được thành 1 byte. Tên lưu ra có dấu bình thường.

**Màn nhập tên (có "Your / Farm's / Dog's" + ô nhập):**
- `func_08004C68` trong `asm/new_game.s` ghép chữ từ `gUnk_080E8934` (Your), `gUnk_080E893C` (Farm's), `gUnk_080E8944` (Dog's). Tiếng Anh thì tên nằm sau ("Your Name"), tiếng Việt cần chữ "Tên" đứng trước, nên viết lại cả cụm trong bản dịch (ví dụ `Tên bạn`, `Tên nông trại`, `Tên chó`).

**Màn xác nhận (4 dòng nhãn + ô giá trị):** vẽ bằng `func_08005278`. 4 nhãn nằm ở `@0xE8958`, `@0xE8968`, `@0xE8978`, `@0xE8988` (cách nhau 16 bytes).
- **Nhãn đầu tiên (`@0xE8958`): từ đầu tiên phải đủ đúng 4 ký tự** (kể cả khoảng trắng), sau đó viết gì cũng được. Ví dụ `Bạn tên` (3 chữ + 1 khoảng trắng + `tên`) chạy, còn `Tên bạn` thì khung bị vẽ thành hàng dấu `+`. Muốn nhãn là 1 từ ngắn thì thêm khoảng trắng cho đủ 4 (`Bạn `, `Tên `). 3 nhãn còn lại không bị. Chưa rõ vì sao, nhưng cách này chạy.
- Muốn dài hơn thì phải sửa code `func_0804E8F0` (hàm vẽ chuỗi), mà hiện chưa cần.

---

<a id="dich-hoi-thoai"></a>
## 4. Dịch hội thoại

Mọi chữ cần dịch nằm trong `data/text/*.txt`. Build bằng `make` thì công cụ `vitext` (C++, tự biên dịch) đọc mấy file này và ghi vô ROM. Không cần Python lúc build.

**Lệnh Python (trong `tools/scripts/`):**

| Muốn... | Chạy |
|---|---|
| Lấy chữ tiếng Anh ra (cần `baserom.gba`) | `python3 tools/scripts/text_dump.py` rồi `python3 tools/scripts/text_en.py fill` |
| Xoá hết chữ tiếng Anh (trước khi đẩy lên GitHub) | `python3 tools/scripts/text_en.py strip` |
| Chuyển khối sang file khác | `python3 tools/scripts/text_move.py <file đích> <id hoặc @0xĐỊACHỈ>` |

- `fill` thêm dòng `EN>` vô mọi khối và thêm khối trống cho chuỗi chưa có. `strip` xoá dòng `EN>` và khối chưa dịch (repo không có chữ tiếng Anh của game).
- `text_move.py` chọn theo **địa chỉ** (`@0x379FC8`) là chắc nhất. Nếu 2 khối trùng id thì chọn theo id sẽ chuyển cả 2.

**Khối chữ:**

```
### 6516 | @0x379FC8 | refs 0 | len 89
EN> Hello, {name}!
EN> Did you come to shop?{wait}
VI> Xin chào, {name}!
VI> Bạn đến mua đồ à?{wait}
```

- Game nhận khối theo **địa chỉ** `@0x...`, id chỉ là nhãn cho dễ nhìn (trùng id cũng không sao).
- Mỗi dòng `VI>` là 1 dòng trong khung chữ, theo thứ tự dòng `EN>`.
- `VI>` rỗng thì chưa dịch, giữ nguyên tiếng Anh.
- Các thẻ (**giữ nguyên**): `{name}` tên người chơi, `{wait}` chờ bấm, `{page}` sang khung mới, `{tab}`, `{XX}` byte hex bất kỳ (ví dụ `{20}` là khoảng trắng), `{{` `}}` dấu ngoặc nhọn thật.
- Khoảng trắng đầu dòng `VI>` được giữ (sau khi bỏ 1 khoảng trắng ngăn cách), khoảng trắng cuối dòng thì bị cắt. Muốn giữ khoảng trắng cuối thì dùng `{20}`.
- Khối chỉ có khoảng trắng tính là chưa dịch.

**Độ dài tối đa của 1 dòng (khung thoại): 27 ký tự.** `{page}` chia khung ra 2 khung riêng, mỗi khung đếm lại từ đầu. Dòng quá dài thì `make` có báo (chỉ cảnh báo, chuỗi vẫn được ghi).

**Thoại dài hơn chữ gốc thì sao?** Thoại là file nhỏ kiểu `RIFF`. Công cụ dựng lại từng file, nên dài hơn chữ Anh cũng được (vừa chỗ thì ghi tại chỗ, không vừa thì để ở cuối ROM, ROM lớn thêm tới 16 MB và con trỏ được sửa).

**Dịch rồi mà game báo thiếu chữ / chữ lạ:** `make` in ra "no glyph" kèm chữ nào chưa có trong font (chuỗi đó giữ tiếng Anh).

---

<a id="dich-giao-dien"></a>
## 5. Dịch chữ menu, cửa hàng, bảng...

Mọi khối `VI>` **không** nằm trong file `RIFF` là chuỗi giao diện (menu, bảng tiền, bản đồ, mô tả dụng cụ...). Cùng 1 file `data/text/*.txt`, cùng cách viết như hội thoại.

**Cách ghi vô ROM (tự động):**
- Vừa chỗ chuỗi gốc: ghi **tại chỗ**, phần dư điền 00.
- Dài hơn: chuỗi đặt ở **cuối ROM** và mọi con trỏ trỏ tới chỗ cũ được sửa lại. Không tìm được con trỏ thì chuỗi bị bỏ qua và báo.
- Xem chi tiết bằng `-v` (`@$(VITEXT) ... -v`): in từng chuỗi là `in place` hay `MOVED`.

**Độ dài tối đa:**

| Chuỗi | Tối đa |
|---|---|
| Menu (bắt đầu `@0xF19E8`) | 12 ký tự |
| Chuỗi giao diện khác | 30 ký tự |
| Hội thoại | 27 ký tự |

Tuỳ chọn của `vitext` trong `Makefile`:

| Tuỳ chọn | Làm gì |
|---|---|
| `--width 27` | độ rộng tối đa dòng hội thoại (cảnh báo) |
| `--ui-width 30` | độ rộng tối đa chuỗi giao diện (cảnh báo) |
| `--limit 0xF19E8-0xF2000=12` | độ rộng tối đa cho 1 vùng địa chỉ (menu). Vùng khác thêm 1 `--limit` |
| `--pad-ui` | độn khoảng trắng cho chuỗi **1 dòng** đủ bằng chuỗi gốc (xem dưới) |
| `-v` | in chi tiết từng chuỗi |

Địa chỉ cuối của menu (`0xF2000`) mình đoán, chưa kiểm tra.

**`--pad-ui` để làm gì:** nhiều khung (bảng tiền, bảng thống kê) **không xoá** chữ cũ, nên chuỗi ngắn hơn bản gốc sẽ để lại mảnh chữ cũ trên màn hình (kiểu chữ "Nappy" còn sót từ "Unhappy"). `--pad-ui` độn khoảng trắng cho đủ độ dài gốc. Chỉ độn chuỗi 1 dòng (không có `0D 0A`, `0C`), vì độn chuỗi nhiều dòng sẽ làm dòng cuối dài quá cửa sổ và bị mất chữ đầu. Muốn tắt cho 1 khối thì thêm `| nopad` vô dòng `###`.

**Bảng 16-bit (`| u16`):** 1 vài chỗ (màn nhập sinh nhật) chữ viết dưới dạng 2 byte/ký tự. Khối có `| u16` ở dòng `###` được ghi 1 byte chữ + `00` cho mỗi ô, phần thiếu độn khoảng trắng tới `len` ô.

**Cửa sổ Tools / Items (mô tả dụng cụ):** tên dụng cụ (như "Copper Fishing Rod") ở game gốc cũng hiển thị lỗi (chữ chồng lên nhau), nên bản dịch nên dùng **tên ngắn** (khoảng 10-12 ký tự). Khối có 3 dòng `EN>` (tên, mô tả, 1 dòng trống) là tên + xuống dòng + mô tả + xuống dòng cuối: nhớ để dòng `VI>` trống thứ 3 giống bản gốc.

---

<a id="lich"></a>
## 6. Lịch (Year, mùa, thứ)

Chữ phía trên của lịch (`Year`, `Spring`..., `Sun`...`Sat`) **không phải font**, mà là **hình (sprite)**. Số 0-9 cũng là sprite; màu đỏ (Chủ nhật), xanh (thứ Bảy) là **cùng hình đó nhưng dùng bảng màu khác**, nên chỉ cần vẽ 1 bộ.

Toàn bộ nằm ở ROM `0x74F55C` - `0x75061C` (134 tile = 4288 byte). Công cụ `calsheet.py` biến nó thành 1 file PNG 256x48 để sửa.

**Lệnh:**

| Muốn... | Chạy |
|---|---|
| Xuất hình ra PNG | `python3 tools/scripts/calsheet.py export --pal pal_obj.bin --png graphics/calendar/labels.png --bin data/calendar/labels.4bpp` |
| Tự vẽ chữ Việt lên PNG (từ `labels.txt`) | `python3 tools/scripts/calsheet.py translate --png graphics/calendar/labels.png --labels data/calendar/labels.txt` |
| Biến PNG thành `labels.4bpp` | `python3 tools/scripts/calsheet.py import --png graphics/calendar/labels.png --bin data/calendar/labels.4bpp` |
| Coi vị trí thật của từng nhãn trên màn hình | `python3 tools/scripts/calsheet.py layout --oam oam.bin` |

`pal_obj.bin` và `oam.bin` lấy từ mGBA: Tools > View memory > **Save Range**, lúc đang mở lịch:
- `05000200`-`05000400` → `pal_obj.bin`
- `07000000`-`07000400` → `oam.bin`

**Bố cục PNG (3 hàng):** hàng 1 là số 0-9 (đừng sửa), hàng 2 là `Year` | Spring | Summer | Fall | Winter, hàng 3 là 7 thứ.

**Chỗ của từng chữ (ngang, tính bằng px trong PNG):**

| Nhãn | Từ x | Tới x | Rộng |
|---|---|---|---|
| Year | 0 | 31 | 32 |
| Spring | 32 | 79 | 48 |
| Summer | 80 | 127 | 48 |
| Fall | 128 | 159 | 32 |
| Winter | 160 | 207 | 48 |
| Mỗi thứ | 24 px mỗi thứ, Sun ở x=0 | | 24 |

Chữ dài hơn ô thì bị cắt (ví dụ "Xuân" bắt đầu ở x=31 là nằm ngoài ô Spring và mất phần trái). `translate` báo lỗi nếu chữ rộng quá, `layout` cho biết vị trí sprite có **GAP** hay **OVERLAP** không. Màu 0 là trong suốt.

**Dịch tự động:** sửa `data/calendar/labels.txt`:
```
year = Năm
spring = Xuân
summer = Hạ
fall = Thu
winter = Đông
sun = CN
mon = T2
...
```
Rồi chạy `translate`, rồi `import`.

**Tuỳ chọn của `translate`:** mặc định chữ được kéo cao và làm đậm cho giống font gốc của lịch.

| Tuỳ chọn | Làm gì |
|---|---|
| `--xbold N`, `--vbold N` | làm đậm ngang / dọc (mặc định 1) |
| `--yscale F` | kéo cao (mặc định 1.2) |
| `--yoff N` | dịch lên / xuống sau khi kéo (mặc định -2) |
| `--thin` | giữ nguyên font mảnh của game |
| `--outline N` | viền bằng màu số N |
| `--fill N` | màu chữ (mặc định tự chọn) |
| `--dy N` | dịch lên / xuống |
| `--align left` | canh trái (mặc định canh giữa) |

Muốn đẹp hơn thì sửa tay PNG (ảnh 4-bit hoặc 8-bit, không interlaced đều được) rồi `import`. Màu bị lệch thì sửa sau cũng được.

**Gắn vô build:** trong `asm/data/data_0813B288.s`, dòng
```
.incbin "baserom.gba", 0x74F34C, 0x1394
```
được thay bằng 3 dòng (tổng giữ đúng `0x1394` byte để không lệch địa chỉ nào):
```
.incbin "baserom.gba", 0x74F34C, 0x210
.incbin "data/calendar/labels.4bpp"
.incbin "baserom.gba", 0x75061C, 0xC4
```
`labels.4bpp` phải đúng **4288 byte** (`import` luôn ghi đúng cỡ). Rồi `touch asm/data/data_0813B288.s` và `make`.

Chữ "No plans..." và các câu nói ngày lễ ở dưới lịch là chuỗi thường, dịch trong `data/text` như mục 5.

---

<a id="sinh-nhat"></a>
## 7. Màn nhập sinh nhật

Màn "Birthday" (nhập mùa + ngày): **mỗi chữ là 1 sprite**, lấy từ bảng 43 ký tự 2 byte `gUnk_080FBD30` (ROM `0xFBD30`).

| Chữ | Địa chỉ | Số ô |
|---|---|---|
| `0`-`9` | `0xFBD30` | 10 |
| Spring | `0xFBD44` | 6 |
| Summer | `0xFBD50` | 6 |
| Fall | `0xFBD5C` | 6 (`Fall  `) |
| Winter | `0xFBD68` | 6 |
| `_` | `0xFBD74` | 1 |
| Birthday | `0xFBD76` | 8 |

Dịch bằng khối `| u16` (xem mục 5), ví dụ:
```
### 9101 | @0xFBD44 | refs 0 | len 6 | u16
VI> Xuân

### 9105 | @0xFBD76 | refs 0 | len 8 | u16
VI> Sinh ra
```
- Tối đa số ô như bảng trên (Birthday chỉ 8 ô, khoảng trắng cũng tính 1 ô, nên `Sanh Nhựt` 9 ký tự bị từ chối: `vitext` báo `needs 9 characters, only 8 slots`).
- **Muốn Birthday dài 9 ký tự** (tối đa, vì sau đó là chuỗi `bad_alloc`): mỗi chữ là 1 sprite, tạo trong `asm/code_0803EE94.s`. Sửa 2 chỗ (cùng cỡ lệnh, không lệch địa chỉ):
  1. Vòng tạo sprite chữ Birthday: `grep -n -B1 "ble .L0806E760" asm/code_0803EE94.s`, đổi `cmp r4, #7` thành `cmp r4, #8` (chữ thứ 9 nằm ở x=72, chữ số 43).
  2. Vòng chép hình chữ vào VRAM: `grep -n -B1 "ble .L0806E3A8" asm/code_0803EE94.s`, đổi `cmp r5, #0x2a` thành `cmp r5, #0x2b`. (Mấy chỗ `cmp r5, #0x2a` khác là vòng khác, đừng đổi.)
  
  Rồi đổi dòng khối thành `len 9 | u16` (xem ví dụ trên), `touch asm/code_0803EE94.s` và `make`. Chữ thứ 9 dùng tile 470-471 của sprite; nếu hình bị hỏng thì đổi lại 2 chỗ trên.
- Tên màn "Name Your" (đảo thứ tự từ) làm ở mục 3.

---

<a id="dong-ho"></a>
## 8. Đồng hồ dưới màn hình

Phần `SP`, `AM`, `Mon`, số giờ ở dưới màn hình **cũng là hình** (font `gClockFont`, ROM `0x75A440`, 0x1004 byte, 128 tile, bảng màu 13 của sprite). Công cụ `clocksheet.py`:

| Muốn... | Chạy |
|---|---|
| Xuất ra PNG | `python3 tools/scripts/clocksheet.py export --rom baserom.gba --png graphics/clock/clockfont.png --bin data/clock/clockfont.4bpp --pal pal_hud.bin --bank 13 --preview preview.png` |
| Tự vẽ chữ Việt (AM/PM, thứ) lên PNG | `python3 tools/scripts/clocksheet.py translate --rom baserom.gba --png graphics/clock/clockfont.png --labels data/clock/clock.txt` |
| Biến PNG thành `.4bpp` | `python3 tools/scripts/clocksheet.py import --png graphics/clock/clockfont.png --bin data/clock/clockfont.4bpp` |
| Xem vị trí, rộng x cao từng chỗ | `python3 tools/scripts/clocksheet.py info --png graphics/clock/clockfont.png` |

`pal_hud.bin` lấy từ mGBA: Tools > View memory > **Save Range** `05000200`-`05000400` (lúc đang thấy đồng hồ).

**Bố cục PNG (128x64 px = 16x8 tile, mỗi tile 8x8 px):** tile số `n` nằm ở `x = (n % 16) * 8`, `y = (n // 16) * 8`.

| Gì | Tile |
|---|---|
| Số 0-9, dấu `:` | 0-10 |
| `SP`, `SU`, `AU`, `WI` (mùa, màu) | 11-18 |
| Chữ Nhật (ngày, tháng, thứ...) | 21-27 |
| `A`, `M`, `P` (AM / PM) | 28, 29, 30 |
| Biểu tượng thời tiết | 32-75 |
| Thứ tiếng Anh: Sun, Mon, Tue, Wed, Thu, Fri, Sat | 96-116 (mỗi thứ **3 tile = 24x8 px**) |

Chữ cao 7 px + 1 px bóng (màu vàng) ở dưới và bên phải, nên mỗi chữ rộng khoảng 7-8 px. Chữ `Fri` nằm vắt qua 2 hàng của PNG (tile 111 ở cuối hàng 6, tile 112-113 ở đầu hàng 7).

**Xem rộng x cao của từng chỗ:**
- `info` in ra từng chỗ (am, pm, sun, mon...): các tile, vị trí trong PNG, cỡ ô (vd `24x8`), và **cỡ chữ đang vẽ** (rộng x cao, từ x nào tới x nào). Thêm `--tiles` để in cả 128 tile, `--tile N` để in từng điểm ảnh của tile N.
- `export ... --preview preview.png` vẽ ảnh phóng to, **có đánh số tile**. Mở ảnh này lên là biết tile nào là gì.
- Mở `clockfont.png` bằng chương trình vẽ (Aseprite, GIMP, Paint.NET...): bật lưới 8x8, thì 1 ô lưới là 1 tile.

**Dịch tự động:** sửa `data/clock/clock.txt` (mỗi dòng 1 cái):
```
am = SA
pm = CH
sun = CN
mon = T2
tue = T3
wed = T4
thu = T5
fri = T6
sat = T7
```
Rồi chạy `translate`, rồi `import`. Công cụ lấy chữ `S`, `T`, `A` và số 0-9 từ chính font của game (đọc từ `baserom.gba`, nên chạy lại bao nhiêu lần cũng được), còn `C`, `H`, `N` (game không có) thì tự vẽ lại theo đúng kiểu (nét 2 px, có bóng). Muốn chữ đẹp hơn thì sửa tay PNG sau cùng rồi `import`.

Độ đậm nét chữ tự vẽ (`S`, `C`, `H`, `N`): `--s thin` (mặc định), `--s thinner` (nét 1 px) hoặc `--s bold` (chữ `S` đậm như game). Muốn riêng 1 từ khác với phần còn lại thì thêm dòng `tên.style = thinner` vô `clock.txt` (ví dụ `pm.style = thinner` chỉ làm `CH` mảnh hơn, còn `CN` ở thứ giữ nguyên).

Tuỳ chọn của `translate`: `--align left` (canh trái, mặc định canh giữa), `--dx N` (dịch ngang N px), `--gap N` (cách giữa 2 chữ, mặc định 1). Từ rộng quá ô thì công cụ báo `TOO WIDE` và bỏ qua từ đó. Muốn vẽ dùng tile khác thì thêm dòng `tên.tiles = số số ...` vô `clock.txt` (ví dụ `pm.tiles = 30 29` để dùng lại `M` chung nếu chưa sửa code).

**AM / PM (cần sửa 1 dòng code):** game vẽ chữ AM/PM bằng cách chép tile vô 2 bộ đệm: chữ đầu (`A` tile 28 nếu giờ từ 0-11, `P` tile 30 nếu từ 12 trở đi) chép mỗi lần cập nhật, còn chữ `M` (tile 29) chép **1 lần** lúc tạo đồng hồ, dùng chung cho cả AM và PM. Nên "SA" và "CH" không vẽ được nếu chưa sửa code (chữ thứ hai `A` với `H` khác nhau).

Cách sửa: bộ đệm của `M` nằm ngay sau bộ đệm chữ đầu, nên chỉ cần chép **2 tile** thay vì 1. Trong `asm/code_0803A8A4.s` (kiếm bằng `grep -n "L0803CF48" asm/code_0803A8A4.s`):
```
.L0803CF48:
	lsls r1, r1, #5
	add r1, r8
	movs r2, #0x82
	lsls r2, r2, #1
	adds r0, r7, r2
	movs r2, #0x20        @ đổi thành #0x40
	bl memcpy
```
Chỉ đổi `movs r2, #0x20` ở ngay chỗ này thành `movs r2, #0x40` (cùng cỡ lệnh, không làm lệch địa chỉ). Khi đó AM dùng tile 28+29 (`SA`), PM dùng tile 30+31 (`CH`, tile 31 trống sẵn). Công cụ đã để `pm` dùng tile 30 31. Nhớ `touch asm/code_0803A8A4.s` rồi `make`. Nếu chữ AM/PM bị lỗi thì đổi lại `#0x20`.

**Gắn vô build:** đổi `.incbin "baserom.gba", 0x75A440, 0x1004` dưới nhãn `gUnk_0875A440:` thành
```
.incbin "data/clock/clockfont.4bpp"
.incbin "baserom.gba", 0x75B440, 4
```
(`clockfont.4bpp` phải đúng 4096 byte; tìm file có nhãn bằng `grep -rn gUnk_0875A440 asm/`). Rồi `touch` file đó và `make`.

---

<a id="nguyen-tac"></a>
## 9. Nguyên tắc

1. **Đừng làm code dài hơn.** Nếu bạn thêm 1 dòng, thì phải bỏ 1 dòng. Có dữ liệu hướng tới địa chỉ trong game, nếu mà thêm nhiều dòng vô file quá, thì game sẽ bị *hư*.
2. Khi đổi font, nhớ chạy `touch asm/data/font16.s` trước khi `make`. Khi đổi hình (lịch, đồng hồ) thì `touch` file `.s` có `.incbin` đó.
3. Đổi 1 đoạn nhỏ thôi, cũng phải build rồi test lại.
4. Nếu game bị *hư*, hãy sửa lại code đã thay đổi.
5. Chữ có dấu: chỉ dùng chữ có trong `vi_wide_charmap.json`. Chữ không có glyph thì chuỗi giữ tiếng Anh.
6. Bản dịch **không** để chữ tiếng Anh của game trong repo (dùng `text_en.py strip`).

---

<a id="cho-chua-file"></a>
## 10. Chỗ chứa mấy file

| Cái | Ở |
|---|---|
| Hình có font chữ | `graphics/fonts/latin.png` |
| Cài đặt Font | `vi16.json`, `vi16.py` |
| Dữ liệu font trong game | `data/font16/` |
| Chữ trong bàn phím | `gUnk_080E89B6` (`asm/data/data_080E8610.s`) |
| Con trỏ, nút, đổi trang | `asm/new_game.s` |
| Nút "End" hàng cuối | ROM text `@0xE8BFC`, `@0xE8C14` |
| Chữ khi lưu game | `gUnk_08100A36` (`asm/data/data_080F9EB8.s`) |
| Code vẽ chữ trong game | `asm/code_iwram.s`, `asm/code_809E804.s` |
| Bản dịch (chữ) | `data/text/**/*.txt` |
| Công cụ ghi chữ vô ROM | `tools/vitext/vitext.cpp` (build bằng `make`) |
| Script Python | `tools/scripts/` |
| Lịch | `graphics/calendar/labels.png`, `data/calendar/labels.txt`, `data/calendar/labels.4bpp`, `asm/data/data_0813B288.s` |
| Đồng hồ dưới màn hình | `graphics/clock/clockfont.png`, `data/clock/clockfont.4bpp` |
| Màn nhập sinh nhật | ROM `0xFBD30`-`0xFBD86` (`gUnk_080FBD30`) |

---

<a id="loi-hay-gap"></a>
## 11. Lỗi hay gặp

| Bị | Do | Sửa |
|---|---|---|
| Sửa font mà game không đổi | quên `touch` | `touch asm/data/font16.s` rồi `make` |
| `make` dừng ở `compare` | so sha1 với ROM gốc, không bao giờ khớp | bỏ `compare` khỏi dòng `all`/`default` (giữ cái target) |
| `vitext: read 0 text file(s)` | `--text` sai thư mục | dùng `--text $(VI_TEXTDIR)` (`data/text`) |
| Dịch xong mà game không đổi | `VI>` rỗng, hoặc đổi `vitext.cpp` mà không xoá bản cũ | `rm -f tools/vitext/vitext` rồi `make` |
| Chữ cũ còn sót trên màn hình (bảng tiền...) | khung không xoá chữ cũ | dùng `--pad-ui` |
| Dòng cuối của khung bị mất vài chữ đầu | độn khoảng trắng chuỗi nhiều dòng | `--pad-ui` chỉ độn chuỗi 1 dòng, hoặc thêm `| nopad` |
| Màn xác nhận tên thành hàng dấu `+` | từ đầu tiên của nhãn đầu không đúng 4 ký tự | thêm khoảng trắng cho đủ 4 (`Bạn `), xem mục 3 |
| Nút đổi bàn phím biến mất | dịch nút "End" mà thiếu ` VN`/` EN` | viết đủ chuỗi 23 ký tự (mục 2) |
| Chuỗi bị "MOVED" lạ | chuỗi dài hơn gốc | bình thường, trừ khi game sai: rút ngắn lại |
| Chữ chồng lên nhau trong cửa sổ Tools | lỗi sẵn trong game gốc | dùng tên ngắn (mục 5) |
| `calsheet.py import` báo PNG lỗi | PNG interlaced | lưu lại không interlaced |
| Chữ lịch bị cắt | chữ rộng quá ô | xem bảng chỗ của chữ (mục 6) |
