# Installation

## Hướng dẫn ngắn gọn:
- Lưu ý cần phải tải tool để xài `makefile`.

-> Nếu không biết tải thì qua [pret](https://github.com/pret/pokeemerald/blob/master/INSTALL.md) coi.

- Tải tool `arm-none-eabi` về máy.

- Clone [notyourav/agbcc] về rồi cài thư viện agbcp vô.

-> Nếu bị thiếu file, chắc là do nhiều file quá, nên không cài được.

Giải pháp là copy trong folder `notyourav`, cái file thiếu qua là được.

Thí dụ như file `libc.a` hoặc là `libgcc.a`.

- Hoặc có thể chạy file [install_agbcp.sh](tools/install_agbcp.sh) để cài.

```
chmod +x ~/tools/install_agbcp.sh
./tools/install_agbcp.sh
```

- Nhớ tải ROM gốc về, rồi để vô, đặt tên là `baserom.gba`.

- Rồi chạy `make`.
- Chắc chắn, nó sẽ hiện FAILED, tại vì mình đổi rất nhiều từ font tới thoại, nhưng chắc chắn sẽ không ảnh hưởng cốt truyện game.

## New instructions

Better instructions will come eventually.

- get a `arm-none-eabi` toolchain (devkitARM probably works)
- get [notyourav/agbcc] (or another fork of agbcc that includes agbcp) and install it into this repository. You can use the install_agbcp.sh script in the tools folder to achieve that.
- get the base rom, put it in root directory as `baserom.gba`
- `make compare`

[notyourav/agbcc]: https://github.com/notyourav/agbcc

## Old instructions

Install the devkitARM toolchain of devkitPro as per [the instructions on their wiki](https://devkitpro.org/wiki/devkitPro_pacman).

Inside the included MSYS2 environment run:

    pacman -S gcc git

To set up the repository:

	git clone https://github.com/not-alons/hmfomt
	git clone https://github.com/pret/agbcc

	cd ./agbcc
	./build.sh
	./install.sh ../hmfomt

	cd ../hmfomt

Place a .gba ROM of Harvest Moon: Friends of Mineral Town (USA) in your hmfomt folder and rename it to "baserom".

To build **hmfomt.gba** and confirm it matches the official ROM image:

	make compare

If an OK is returned, then the installation went smoothly.
