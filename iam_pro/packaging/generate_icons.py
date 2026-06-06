"""
Generate IAM Pro app icons — IAM Monogram design.

  Background : #5C6BC0 slate-blue rounded square
  Foreground : "IAM" bold white, centred
  Accent     : thin white rule below the letters

Outputs:
  packaging/icon.png   — master 1024x1024 PNG
  packaging/icon.ico   — Windows multi-resolution (16→256 px)
  packaging/icon.icns  — macOS (requires macOS; uses iconutil)

Run from the iam_pro/ directory:
    python3 packaging/generate_icons.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow is required: pip install Pillow")

# ── Paths ─────────────────────────────────────────────────────────────────────
PKG_DIR = Path(__file__).parent

# ── Design constants ──────────────────────────────────────────────────────────
BG_COLOR   = (92, 107, 192)   # #5C6BC0 slate blue
TEXT_COLOR = (255, 255, 255)  # white
LINE_ALPHA = 180              # rule opacity (0-255)

# Bold font search order — first match wins
_FONT_CANDIDATES = [
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/SFNS.ttf",
    # Windows
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\ariblk.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
]


def _find_font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Last resort: Pillow's built-in bitmap font (looks rough at large sizes)
    return ImageFont.load_default()


# ── Core drawing function ─────────────────────────────────────────────────────

def draw_icon(px: int) -> Image.Image:
    """Render the IAM monogram at *px* × *px* pixels (RGBA)."""
    img  = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded-square background
    radius = max(2, int(px * 0.18))
    draw.rounded_rectangle([0, 0, px - 1, px - 1],
                           radius=radius, fill=BG_COLOR)

    # "IAM" text — scale font to ~38% of the icon width
    font_px = max(8, int(px * 0.38))
    font    = _find_font(font_px)

    text = "IAM"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw   = bbox[2] - bbox[0]
    th   = bbox[3] - bbox[1]

    # Centre, shifted slightly above middle to leave room for the rule
    x = (px - tw) / 2 - bbox[0]
    y = (px - th) / 2 - bbox[1] - int(px * 0.05)

    draw.text((x, y), text, fill=TEXT_COLOR, font=font)

    # Thin horizontal rule below text (skip at very small sizes)
    if px >= 32:
        rule_y  = int(y + th + int(px * 0.07))
        rule_x0 = int(px * 0.22)
        rule_x1 = int(px * 0.78)
        lw      = max(1, px // 80)
        rule_color = (*TEXT_COLOR, LINE_ALPHA)
        draw.line([(rule_x0, rule_y), (rule_x1, rule_y)],
                  fill=rule_color, width=lw)

    return img


# ── Windows .ico ──────────────────────────────────────────────────────────────

_ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def create_ico(dest: Path) -> None:
    print(">>> Building icon.ico …")
    master = draw_icon(256)

    # Render each size individually for crisp edges
    frames = [draw_icon(s).convert("RGBA") for s in _ICO_SIZES]
    frames[0].save(
        str(dest),
        format="ICO",
        sizes=[(s, s) for s in _ICO_SIZES],
        append_images=frames[1:],
    )
    print(f"    Saved: {dest}  ({dest.stat().st_size // 1024} KB)")


# ── macOS .icns ───────────────────────────────────────────────────────────────

# macOS iconset filenames → logical pixel size
_ICONSET_MAP = {
    "icon_16x16.png":      16,
    "icon_16x16@2x.png":   32,
    "icon_32x32.png":      32,
    "icon_32x32@2x.png":   64,
    "icon_128x128.png":   128,
    "icon_128x128@2x.png":256,
    "icon_256x256.png":   256,
    "icon_256x256@2x.png":512,
    "icon_512x512.png":   512,
    "icon_512x512@2x.png":1024,
}


def create_icns(dest: Path) -> None:
    if sys.platform != "darwin":
        print(">>> Skipping icon.icns (requires macOS iconutil)")
        return

    print(">>> Building icon.icns …")
    iconset = PKG_DIR / "IAMPro.iconset"
    iconset.mkdir(exist_ok=True)

    for fname, size in _ICONSET_MAP.items():
        img = draw_icon(size)
        img.save(str(iconset / fname))

    result = subprocess.run(
        ["iconutil", "-c", "icns", str(iconset), "-o", str(dest)],
        capture_output=True, text=True,
    )
    shutil.rmtree(iconset, ignore_errors=True)

    if result.returncode != 0:
        print(f"    ERROR: iconutil failed — {result.stderr.strip()}")
        print("    (PNG master is still available as icon.png)")
    else:
        print(f"    Saved: {dest}  ({dest.stat().st_size // 1024} KB)")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    print("═" * 50)
    print("  IAM Pro Icon Generator — IAM Monogram")
    print("═" * 50)

    # Master PNG (useful for documentation / README)
    master_path = PKG_DIR / "icon.png"
    master = draw_icon(1024)
    master.save(str(master_path))
    print(f">>> Master PNG saved: {master_path}  (1024×1024)")

    create_ico(PKG_DIR / "icon.ico")
    create_icns(PKG_DIR / "icon.icns")

    print()
    print("Done.  Files written to packaging/:")
    for f in ("icon.png", "icon.ico", "icon.icns"):
        p = PKG_DIR / f
        if p.exists():
            print(f"  {f:20}  {p.stat().st_size // 1024:>4} KB")


if __name__ == "__main__":
    main()
