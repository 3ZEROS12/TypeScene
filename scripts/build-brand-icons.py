#!/usr/bin/env python3
"""
Generate TypeScene (`t_`) brand icons in tactile paper-ink keycap aesthetic:
  - public/favicon.svg
  - public/favicon.ico (16, 24, 32, 48, 64, 128, 256 PNG-in-ICO)
  - public/imgs/logo/typescene-192.png
  - public/imgs/logo/typescene-512.png

Requires Pillow (PIL) for supersampled typography and smooth keycap shading.
"""

from __future__ import annotations

import os
import struct
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
LOGO_DIR = PUBLIC / "imgs" / "logo"

CANVAS = 2048

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\georgiab.ttf",
    r"C:\Windows\Fonts\cambriab.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
]


def load_serif_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size=size)
    raise RuntimeError("No supported Windows font found (tried georgiab.ttf, cambriab.ttf, consolab.ttf)")


def vertical_gradient(width: int, height: int, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int]) -> Image.Image:
    grad_1d = Image.new("RGBA", (1, height))
    pixels = []
    denom = max(1, height - 1)
    for y in range(height):
        t = y / denom
        r = int(round(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * t))
        g = int(round(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * t))
        b = int(round(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * t))
        pixels.append((r, g, b, 255))
    grad_1d.putdata(pixels)
    return grad_1d.resize((width, height), Image.Resampling.BILINEAR)


def rounded_mask(size: int, box: tuple[int, int, int, int], radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle(box, radius=radius, fill=255)
    return mask


def paste_masked_gradient(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    radius: int,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
) -> None:
    x0, y0, x1, y1 = box
    grad = vertical_gradient(x1 - x0, y1 - y0, top_rgb, bottom_rgb)
    full_grad = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    full_grad.paste(grad, (x0, y0))
    mask = rounded_mask(canvas.size[0], box, radius)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(full_grad, (0, 0), mask)
    canvas.alpha_composite(layer)


def render_master() -> Image.Image:
    img = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))

    # Outer shell geometry (~4.5% margin -> crisp desktop grid fit)
    margin = 92
    outer_box = (margin, margin, CANVAS - margin, CANVAS - margin)
    outer_w = outer_box[2] - outer_box[0]
    outer_radius = int(round(outer_w * 0.22))

    # 1. Soft drop shadow beneath dark keycap base
    shadow_layer = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    shadow_offset_y = 34
    shadow_box = (
        outer_box[0] + 6,
        outer_box[1] + shadow_offset_y,
        outer_box[2] - 6,
        outer_box[3] + shadow_offset_y,
    )
    shadow_draw.rounded_rectangle(shadow_box, radius=outer_radius, fill=(24, 21, 18, 72))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=38))
    img.alpha_composite(shadow_layer)

    # 2. Outer dark charcoal-slate keycap base (#2E2B27 -> #1C1A18)
    paste_masked_gradient(img, outer_box, outer_radius, (0x2E, 0x2B, 0x27), (0x1C, 0x1A, 0x18))

    # Subtle top-inner rim highlight on the dark shell for sculpted separation on dark wallpapers
    rim_layer = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    rim_draw = ImageDraw.Draw(rim_layer)
    rim_draw.rounded_rectangle(
        (outer_box[0] + 4, outer_box[1] + 4, outer_box[2] - 4, outer_box[3] - 4),
        radius=outer_radius - 4,
        outline=(255, 255, 255, 28),
        width=8,
    )
    img.alpha_composite(rim_layer)

    # 3. Elevated warm-ivory keycap top face (tactile deeper bottom skirt)
    inset_x = int(round(outer_w * 0.068))
    inset_top = int(round(outer_w * 0.056))
    inset_bottom = int(round(outer_w * 0.132))
    face_box = (
        outer_box[0] + inset_x,
        outer_box[1] + inset_top,
        outer_box[2] - inset_x,
        outer_box[3] - inset_bottom,
    )
    face_w = face_box[2] - face_box[0]
    face_h = face_box[3] - face_box[1]
    face_radius = int(round(face_w * 0.19))

    # Subtle contact shadow directly beneath the elevated face onto the bottom skirt
    face_shadow = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    fs_draw = ImageDraw.Draw(face_shadow)
    fs_draw.rounded_rectangle(
        (face_box[0], face_box[1] + 18, face_box[2], face_box[3] + 22),
        radius=face_radius,
        fill=(12, 10, 9, 130),
    )
    face_shadow = face_shadow.filter(ImageFilter.GaussianBlur(radius=16))
    # Clip face shadow inside outer shell
    outer_mask = rounded_mask(CANVAS, outer_box, outer_radius)
    clipped_fs = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    clipped_fs.paste(face_shadow, (0, 0), outer_mask)
    img.alpha_composite(clipped_fs)

    # Warm ivory paper gradient (#FCFBF7 -> #EEE8DC)
    paste_masked_gradient(img, face_box, face_radius, (0xFC, 0xFB, 0xF7), (0xEE, 0xE8, 0xDC))

    # Delicate stone border + crisp top specular highlight hairline
    face_border = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    fb_draw = ImageDraw.Draw(face_border)
    fb_draw.rounded_rectangle(face_box, radius=face_radius, outline=(0xD4, 0xCB, 0xB9, 255), width=8)
    face_border_mask = rounded_mask(CANVAS, face_box, face_radius)

    spec_layer = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    spec_draw = ImageDraw.Draw(spec_layer)
    spec_draw.rounded_rectangle(
        (face_box[0] + 6, face_box[1] + 8, face_box[2] - 6, face_box[3] - 6),
        radius=face_radius - 6,
        outline=(255, 255, 255, 190),
        width=10,
    )
    # Fade specular highlight down after top third
    spec_fade = Image.new("L", (1, CANVAS), 0)
    fade_data = []
    for y in range(CANVAS):
        if y < face_box[1]:
            fade_data.append(0)
        elif y < face_box[1] + face_h * 0.18:
            ratio = 1.0 - (y - face_box[1]) / (face_h * 0.18)
            fade_data.append(int(255 * (ratio ** 1.6)))
        else:
            fade_data.append(0)
    spec_fade.putdata(fade_data)
    spec_fade_full = spec_fade.resize((CANVAS, CANVAS), Image.Resampling.BILINEAR)
    combined_spec_mask = ImageChops.multiply(face_border_mask, spec_fade_full)
    clipped_spec = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    clipped_spec.paste(spec_layer, (0, 0), combined_spec_mask)
    img.alpha_composite(face_border)
    img.alpha_composite(clipped_spec)

    # 4. Typography: Georgia Bold lowercase 't' + Muted Teal rounded '_'
    font = load_serif_font(1240)
    measure_img = Image.new("L", (CANVAS, CANVAS), 0)
    measure_draw = ImageDraw.Draw(measure_img)
    bbox = measure_draw.textbbox((0, 0), "t", font=font)
    t_w = bbox[2] - bbox[0]
    t_h = bbox[3] - bbox[1]

    u_w = int(round(t_w * 0.86))
    u_h = int(round(t_h * 0.142))
    gap = int(round(t_w * 0.14))
    group_w = t_w + gap + u_w

    face_cx = (face_box[0] + face_box[2]) / 2.0
    face_cy = (face_box[1] + face_box[3]) / 2.0

    # Optical centering inside ivory keycap face
    group_left = int(round(face_cx - group_w / 2.0 - 10))
    t_target_top = int(round(face_cy - t_h / 2.0 + 4))
    draw_x = group_left - bbox[0]
    draw_y = t_target_top - bbox[1]

    text_layer = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    text_draw.text((draw_x, draw_y), "t", font=font, fill=(0x1F, 0x1D, 0x1A, 255))
    img.alpha_composite(text_layer)

    # Muted teal cursor bar '_' aligned with baseline of 't'
    t_bottom = t_target_top + t_h
    u_x0 = group_left + t_w + gap
    u_x1 = u_x0 + u_w
    u_y1 = t_bottom - int(round(u_h * 0.02))
    u_y0 = u_y1 - u_h
    u_radius = int(round(u_h * 0.36))

    paste_masked_gradient(img, (u_x0, u_y0, u_x1, u_y1), u_radius, (0x3A, 0x84, 0x7F), (0x24, 0x62, 0x5E))

    return img


def encode_ico(entries: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dirs = []
    blobs = []
    for size, png_bytes in entries:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        dirs.append(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png_bytes), offset))
        blobs.append(png_bytes)
        offset += len(png_bytes)
    return header + b"".join(dirs) + b"".join(blobs)


def image_to_png_bytes(img: Image.Image, size: int) -> bytes:
    resized = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = BytesIO()
    resized.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


SVG_CONTENT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <defs>
    <linearGradient id="ts-shell" x1="32" y1="3" x2="32" y2="61" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#2E2B27"/>
      <stop offset="1" stop-color="#1C1A18"/>
    </linearGradient>
    <linearGradient id="ts-face" x1="32" y1="6.5" x2="32" y2="53.5" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FCFBF7"/>
      <stop offset="1" stop-color="#EEE8DC"/>
    </linearGradient>
    <linearGradient id="ts-teal" x1="39" y1="38.5" x2="39" y2="43.5" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#3A847F"/>
      <stop offset="1" stop-color="#24625E"/>
    </linearGradient>
  </defs>
  <rect x="3" y="3" width="58" height="58" rx="13" fill="url(#ts-shell)"/>
  <rect x="7" y="6.5" width="50" height="47" rx="9" fill="url(#ts-face)" stroke="#D4CBB9" stroke-width="1"/>
  <text x="16.2" y="42.2" fill="#1F1D1A" font-family="Georgia, 'Times New Roman', serif" font-size="34" font-weight="700">t</text>
  <rect x="31.5" y="38.2" width="16.5" height="4.4" rx="1.6" fill="url(#ts-teal)"/>
</svg>
"""


def main() -> None:
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    master = render_master()

    svg_path = PUBLIC / "favicon.svg"
    svg_path.write_text(SVG_CONTENT, encoding="utf-8")

    ico_sizes = [16, 24, 32, 48, 64, 128, 256]
    ico_entries = [(sz, image_to_png_bytes(master, sz)) for sz in ico_sizes]
    ico_path = PUBLIC / "favicon.ico"
    ico_path.write_bytes(encode_ico(ico_entries))

    for pwa_sz in (192, 512):
        png_bytes = image_to_png_bytes(master, pwa_sz)
        (LOGO_DIR / f"typescene-{pwa_sz}.png").write_bytes(png_bytes)

    for p in (
        svg_path,
        ico_path,
        LOGO_DIR / "typescene-192.png",
        LOGO_DIR / "typescene-512.png",
    ):
        print(f"Generated {p.relative_to(ROOT)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
