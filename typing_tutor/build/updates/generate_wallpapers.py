#!/usr/bin/env python3
"""
generate_wallpapers.py — Generate 3 high-resolution (1920x1080) photorealistic-style
typing-themed SVG wallpapers for TypeCraft LAN and save them into ./wallpapers/.

Run from the root folder (same folder as lan_server.py):
    python generate_wallpapers.py

Zero external dependencies required (uses only Python 3 standard library).
"""

import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "wallpapers")


def make_keycaps(cols, rows, start_x, start_y, key_w, key_h, gap, fill_top, fill_side, stroke, glow=None):
    """Build a perspective-shaded row/grid of mechanical keycaps."""
    parts = []
    for r in range(rows):
        offset_x = r * (key_w * 0.28)
        for c in range(cols):
            x = start_x + c * (key_w + gap) + offset_x
            y = start_y + r * (key_h + gap)
            # Soft drop shadow
            parts.append(
                f'<rect x="{x + 4:.1f}" y="{y + 6:.1f}" width="{key_w}" height="{key_h}" rx="10" '
                f'fill="#000000" fill-opacity="0.22"/>'
            )
            # Keycap skirt/side
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{key_w}" height="{key_h}" rx="10" '
                f'fill="{fill_side}" stroke="{stroke}" stroke-width="1.2"/>'
            )
            # Keycap top face
            parts.append(
                f'<rect x="{x + 6:.1f}" y="{y + 4:.1f}" width="{key_w - 12}" height="{key_h - 14}" rx="7" '
                f'fill="{fill_top}"/>'
            )
            if glow:
                parts.append(
                    f'<rect x="{x + 2:.1f}" y="{y + key_h - 5:.1f}" width="{key_w - 4}" height="3" rx="1.5" '
                    f'fill="{glow}" fill-opacity="0.55"/>'
                )
    return "\n    ".join(parts)


def wallpaper_classroom_sunlight():
    keys = make_keycaps(
        cols=11, rows=3, start_x=110, start_y=770,
        key_w=86, key_h=66, gap=14,
        fill_top="url(#keyTopLight)", fill_side="#cbd5e1", stroke="#94a3b8"
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
  <defs>
    <linearGradient id="deskBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#f8fafc"/>
      <stop offset="42%" stop-color="#e0f2fe"/>
      <stop offset="78%" stop-color="#fef3c7"/>
      <stop offset="100%" stop-color="#e7d3b7"/>
    </linearGradient>
    <radialGradient id="sunGlow" cx="18%" cy="18%" r="65%">
      <stop offset="0%" stop-color="#fffbeb" stop-opacity="0.95"/>
      <stop offset="45%" stop-color="#fde68a" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="keyTopLight" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#e2e8f0"/>
    </linearGradient>
    <filter id="bokeh"><feGaussianBlur stdDeviation="28"/></filter>
    <filter id="softBlur"><feGaussianBlur stdDeviation="12"/></filter>
  </defs>
  <rect width="1920" height="1080" fill="url(#deskBg)"/>
  <rect width="1920" height="1080" fill="url(#sunGlow)"/>
  <!-- Soft bokeh window light -->
  <g filter="url(#bokeh)" opacity="0.55">
    <circle cx="1520" cy="210" r="190" fill="#bae6fd"/>
    <circle cx="1690" cy="340" r="140" fill="#fef08a"/>
    <circle cx="320" cy="180" r="220" fill="#ffffff"/>
    <circle cx="1180" cy="260" r="110" fill="#bbf7d0"/>
  </g>
  <!-- Warm oak desk plane -->
  <polygon points="0,700 1920,620 1920,1080 0,1080" fill="#d6b995" fill-opacity="0.45"/>
  <!-- Blurred notebook edge top-right -->
  <g filter="url(#softBlur)" opacity="0.45" transform="rotate(-12 1560 760)">
    <rect x="1380" y="610" width="460" height="320" rx="18" fill="#ffffff"/>
    <rect x="1380" y="610" width="28" height="320" rx="8" fill="#2563eb"/>
  </g>
  <!-- Modern matte-white keyboard base -->
  <g transform="rotate(-3 650 880)">
    <rect x="78" y="742" width="1180" height="295" rx="26" fill="#0f172a" fill-opacity="0.12"/>
    <rect x="70" y="734" width="1180" height="295" rx="26" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="3"/>
    {keys}
  </g>
</svg>
'''


def wallpaper_focus_studio():
    keys = make_keycaps(
        cols=13, rows=3, start_x=290, start_y=760,
        key_w=92, key_h=68, gap=14,
        fill_top="url(#keyTopDark)", fill_side="#0f172a", stroke="#334155", glow="#38bdf8"
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
  <defs>
    <linearGradient id="studioBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#020617"/>
      <stop offset="50%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <radialGradient id="cyanGlow" cx="25%" cy="75%" r="55%">
      <stop offset="0%" stop-color="#06b6d4" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#06b6d4" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="amberGlow" cx="78%" cy="30%" r="50%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="#f59e0b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="keyTopDark" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#334155"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <filter id="bokehDark"><feGaussianBlur stdDeviation="36"/></filter>
  </defs>
  <rect width="1920" height="1080" fill="url(#studioBg)"/>
  <rect width="1920" height="1080" fill="url(#cyanGlow)"/>
  <rect width="1920" height="1080" fill="url(#amberGlow)"/>
  <!-- Ambient studio bokeh -->
  <g filter="url(#bokehDark)" opacity="0.5">
    <circle cx="380" cy="240" r="140" fill="#0ea5e9"/>
    <circle cx="1520" cy="220" r="180" fill="#f59e0b"/>
    <circle cx="980" cy="180" r="120" fill="#6366f1"/>
  </g>
  <!-- Sleek dark slate desk & backlit mechanical keyboard -->
  <rect x="240" y="728" width="1440" height="310" rx="28" fill="#020617" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="2.5"/>
  {keys}
</svg>
'''


def wallpaper_heritage_keys():
    keys = make_keycaps(
        cols=11, rows=2, start_x=220, start_y=820,
        key_w=96, key_h=72, gap=16,
        fill_top="url(#keyTopWarm)", fill_side="#78716c", stroke="#57534e"
    )
    vintage_keys = []
    for i, cx in enumerate([520, 650, 780, 910, 1040, 1170, 1300]):
        cy = 340 + (i % 2) * 34
        vintage_keys.append(f'<circle cx="{cx}" cy="{cy}" r="38" fill="#d6d3d1" stroke="#b45309" stroke-width="5"/>')
        vintage_keys.append(f'<circle cx="{cx}" cy="{cy}" r="28" fill="#fafaf9"/>')
    vintage_svg = "\n    ".join(vintage_keys)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
  <defs>
    <linearGradient id="heritageBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#f5f5f4"/>
      <stop offset="50%" stop-color="#e7e5e4"/>
      <stop offset="100%" stop-color="#d6d3d1"/>
    </linearGradient>
    <linearGradient id="keyTopWarm" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#fafaf9"/>
      <stop offset="100%" stop-color="#e7e5e4"/>
    </linearGradient>
    <filter id="vintageBlur"><feGaussianBlur stdDeviation="10"/></filter>
  </defs>
  <rect width="1920" height="1080" fill="url(#heritageBg)"/>
  <!-- Softly blurred vintage typewriter keys in upper background -->
  <g filter="url(#vintageBlur)" opacity="0.55">
    {vintage_svg}
  </g>
  <!-- Warm linen desk mat -->
  <rect x="0" y="700" width="1920" height="380" fill="#a8a29e" fill-opacity="0.22"/>
  <!-- Modern tactile keyboard foreground -->
  <rect x="176" y="788" width="1360" height="240" rx="24" fill="#44403c" fill-opacity="0.16"/>
  <rect x="168" y="780" width="1360" height="240" rx="24" fill="#e7e5e4" stroke="#a8a29e" stroke-width="3"/>
  {keys}
</svg>
'''


WALLPAPERS = [
    ("classroom_sunlight.svg", wallpaper_classroom_sunlight),
    ("focus_studio.svg", wallpaper_focus_studio),
    ("heritage_keys.svg", wallpaper_heritage_keys),
]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for filename, builder in WALLPAPERS:
        out_path = os.path.join(OUT_DIR, filename)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(builder())
        print(f"  [CREATED] wallpapers/{filename}")
    print("-" * 55)
    print(f"  Done! {len(WALLPAPERS)} wallpapers saved to: {OUT_DIR}")
    print("  Open Teacher Portal -> Data & Export to select them.")


if __name__ == "__main__":
    main()