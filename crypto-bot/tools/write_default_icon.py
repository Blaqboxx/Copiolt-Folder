from __future__ import annotations

from pathlib import Path
import struct


def build_default_ico() -> bytes:
    # Build a minimal valid ICO containing a single 16x16 32-bpp image.
    width = 16
    height = 16
    bpp = 32

    # ICONDIR
    reserved = 0
    icontype = 1
    count = 1
    header = struct.pack('<HHH', reserved, icontype, count)

    # BITMAPINFOHEADER for ICO (height is doubled: XOR + AND)
    bi_size = 40
    bi_width = width
    bi_height = height * 2
    bi_planes = 1
    bi_bitcount = bpp
    bi_compression = 0
    bi_sizeimage = width * height * 4
    bi_xppm = 0
    bi_yppm = 0
    bi_clrused = 0
    bi_clrimportant = 0

    bmp_header = struct.pack(
        '<IIIHHIIIIII',
        bi_size,
        bi_width,
        bi_height,
        bi_planes,
        bi_bitcount,
        bi_compression,
        bi_sizeimage,
        bi_xppm,
        bi_yppm,
        bi_clrused,
        bi_clrimportant,
    )

    # Pixel data (BGRA, bottom-up). Use a simple purple/blue fill: #667eea
    b, g, r, a = 0xEA, 0x7E, 0x66, 0xFF
    row = bytes([b, g, r, a]) * width
    pixel_data = row * height  # solid fill

    # AND mask: 1-bit per pixel, rows padded to 32 bits. All 0 => fully opaque.
    and_row_bytes = ((width + 31) // 32) * 4
    and_mask = b'\x00' * (and_row_bytes * height)

    image = bmp_header + pixel_data + and_mask

    # ICONDIRENTRY
    image_offset = 6 + 16  # ICONDIR + ICONDIRENTRY
    bytes_in_res = len(image)
    entry = struct.pack(
        '<BBBBHHII',
        width,
        height,
        0,  # color count
        0,  # reserved
        1,  # planes
        bpp,
        bytes_in_res,
        image_offset,
    )

    return header + entry + image


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    out_path = repo_root / 'assets' / 'app.ico'
    out_path.parent.mkdir(parents=True, exist_ok=True)

    data = build_default_ico()
    if out_path.exists():
        try:
            existing = out_path.read_bytes()
            if existing == data:
                print(f'Icon already exists: {out_path} ({len(data)} bytes)')
                return 0
        except Exception:
            pass

    out_path.write_bytes(data)
    print(f'Wrote {out_path} ({len(data)} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
