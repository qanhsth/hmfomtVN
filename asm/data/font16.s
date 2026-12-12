    .section .rodata
    .align 2
    .global gFont16Half
gFont16Half:
    .incbin "data/font16/font_half.bin"
    .global gFont16Index
gFont16Index:
    .incbin "data/font16/font_index.bin"
    .global gFont16Wide
gFont16Wide:
    .incbin "data/font16/font_wide.bin"
    .global gFont16WideIndex
gFont16WideIndex:
    .incbin "data/font16/font_wide_index.bin"