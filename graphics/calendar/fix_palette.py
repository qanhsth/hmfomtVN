
from PIL import Image
import sys

def restore_palette(new_file, org_file, output_file):
    new_img = Image.open(new_file).convert("P")
    org_img = Image.open(org_file).convert("P")

    new_palette = new_img.getpalette()
    org_palette = org_img.getpalette()

    # Build a mapping from new palette indices to original indices.
    org_colors = {}
    for i in range(256):
        color = tuple(org_palette[i * 3:i * 3 + 3])
        org_colors.setdefault(color, i)

    mapping = []
    for i in range(256):
        color = tuple(new_palette[i * 3:i * 3 + 3])
        mapping.append(org_colors.get(color, 0))

    # Remap pixel indices.
    pixels = list(new_img.getdata())
    converted = [mapping[p] for p in pixels]

    new_img.putdata(converted)
    new_img.putpalette(org_palette)
    new_img.save(output_file)

    print(f"Saved: {output_file}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python3 fix_palette.py new.png org.png output.png")
        sys.exit(1)

    restore_palette(sys.argv[1], sys.argv[2], sys.argv[3])

