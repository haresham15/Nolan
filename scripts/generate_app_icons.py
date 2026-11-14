#!/usr/bin/env python3
"""
Generates crisp Arc Cyan / Forged Carbon desktop app icons for Tauri v2 & Windows Shell.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def generate_icons():
    icons_dir = Path(__file__).parent.parent / "apps" / "desktop-shell" / "src-tauri" / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)

    sizes = [32, 128, 256, 512]
    images = {}

    for size in sizes:
        img = Image.new("RGBA", (size, size), color=(10, 15, 23, 255))
        draw = ImageDraw.Draw(img)

        # Draw outer rounded border in Arc Cyan
        border_width = max(1, size // 24)
        margin = max(2, size // 16)
        draw.rounded_rectangle(
            [margin, margin, size - margin, size - margin],
            radius=max(4, size // 5),
            outline=(56, 189, 248, 240),
            width=border_width
        )

        # Draw glowing inner badge
        inner_margin = margin + border_width * 2
        draw.rounded_rectangle(
            [inner_margin, inner_margin, size - inner_margin, size - inner_margin],
            radius=max(3, size // 6),
            fill=(15, 23, 38, 255)
        )

        # Draw stylized "J" in center
        center_x = size // 2
        center_y = size // 2
        line_w = max(2, size // 10)
        top_y = center_y - (size // 4)
        stem_x = center_x + (size // 8)
        bottom_y = center_y + (size // 4)
        hook_x = center_x - (size // 6)

        # J Stem
        draw.line([(stem_x, top_y), (stem_x, bottom_y - line_w)], fill=(56, 189, 248, 255), width=line_w)
        # J Top Bar
        draw.line([(stem_x - (size // 4), top_y), (stem_x + (size // 10), top_y)], fill=(56, 189, 248, 255), width=line_w)
        # J Curve Bottom
        draw.arc([hook_x, bottom_y - (line_w * 2), stem_x, bottom_y], start=0, end=180, fill=(56, 189, 248, 255), width=line_w)

        images[size] = img

    # Save target files
    images[32].save(icons_dir / "32x32.png")
    images[128].save(icons_dir / "128x128.png")
    images[512].save(icons_dir / "icon.png")

    # Save ICO bundle
    images[256].save(icons_dir / "icon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"[+] Tauri v2 and Windows desktop icons generated in: {icons_dir}")


if __name__ == "__main__":
    generate_icons()
