#!/usr/bin/env python3
"""
Generate 16 diverse South African student avatars (SVG) and package them into a ZIP file.
Run with:  python generate_avatars_zip.py
No external libraries required (uses only Python 3 standard library).
"""

import os
import zipfile

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatars")
ZIP_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sa_student_avatars.zip")

# 16 South African student avatar definitions
AVATARS = [
    {"file": "avatar_01.svg", "bg": "#15803d", "skin": "#6b3f2a", "hair": "#1c120e", "shirt": "#166534", "accent": "#facc15", "style": "cornrows", "extra": "beads"},
    {"file": "avatar_02.svg", "bg": "#1d4ed8", "skin": "#5c3621", "hair": "#17110d", "shirt": "#1e3a8a", "accent": "#ffffff", "style": "short", "extra": "tie"},
    {"file": "avatar_03.svg", "bg": "#9f1239", "skin": "#b87a56", "hair": "#1a1412", "shirt": "#881337", "accent": "#fde68a", "style": "ponytail", "extra": "glasses"},
    {"file": "avatar_04.svg", "bg": "#0369a1", "skin": "#f2cbb0", "hair": "#6b4423", "shirt": "#c2b280", "accent": "#0f766e", "style": "curly", "extra": "cap"},
    {"file": "avatar_05.svg", "bg": "#047857", "skin": "#c68652", "hair": "#2c1b12", "shirt": "#15803d", "accent": "#facc15", "style": "bun", "extra": "zipper"},
    {"file": "avatar_06.svg", "bg": "#1f2937", "skin": "#4a2a1b", "hair": "#140e0b", "shirt": "#111827", "accent": "#eab308", "style": "twists", "extra": "jersey"},
    {"file": "avatar_07.svg", "bg": "#1e40af", "skin": "#c4845a", "hair": "#1e3a8a", "shirt": "#f8fafc", "accent": "#1e3a8a", "style": "hijab", "extra": "crest"},
    {"file": "avatar_08.svg", "bg": "#475569", "skin": "#633822", "hair": "#140d0a", "shirt": "#64748b", "accent": "#f1f5f9", "style": "fade", "extra": "tie"},
    {"file": "avatar_09.svg", "bg": "#065f46", "skin": "#f5d3bc", "hair": "#e0b354", "shirt": "#14532d", "accent": "#ffffff", "style": "braid", "extra": "none"},
    {"file": "avatar_10.svg", "bg": "#2563eb", "skin": "#b5744a", "hair": "#241710", "shirt": "#1d4ed8", "accent": "#facc15", "style": "short", "extra": "badge"},
    {"file": "avatar_11.svg", "bg": "#b91c1c", "skin": "#a86b49", "hair": "#141110", "shirt": "#dc2626", "accent": "#ffffff", "style": "short", "extra": "glasses"},
    {"file": "avatar_12.svg", "bg": "#831843", "skin": "#54301c", "hair": "#120c09", "shirt": "#9d174d", "accent": "#ffffff", "style": "puffs", "extra": "none"},
    {"file": "avatar_13.svg", "bg": "#0f766e", "skin": "#663c25", "hair": "#1a110c", "shirt": "#115e59", "accent": "#f97316", "style": "braids", "extra": "beads"},
    {"file": "avatar_14.svg", "bg": "#312e81", "skin": "#59331f", "hair": "#140d0a", "shirt": "#1e1b4b", "accent": "#38bdf8", "style": "fade", "extra": "glasses"},
    {"file": "avatar_15.svg", "bg": "#0284c7", "skin": "#f7dac5", "hair": "#e5be67", "shirt": "#93c5fd", "accent": "#1e3a8a", "style": "short", "extra": "freckles"},
    {"file": "avatar_16.svg", "bg": "#1e3a8a", "skin": "#4d2b1a", "hair": "#140d0a", "shirt": "#facc15", "accent": "#1e3a8a", "style": "locs", "extra": "jersey"},
]


def make_svg(a):
    bg, skin, hair, shirt, accent = a["bg"], a["skin"], a["hair"], a["shirt"], a["accent"]
    style, extra = a["style"], a["extra"]
    aid = a["file"].replace(".", "_")

    hair_svg = ""
    if style == "cornrows":
        hair_svg = f'<path d="M34 52 C34 26, 94 26, 94 52 L92 60 C80 42, 48 42, 36 60 Z" fill="url(#hair_{aid})"/>' \
                   f'<path d="M44 33 L44 48 M54 30 L54 45 M64 29 L64 44 M74 30 L74 45 M84 33 L84 48" stroke="#ffffff" stroke-opacity="0.18" stroke-width="1.8" stroke-linecap="round"/>'
    elif style == "short":
        hair_svg = f'<path d="M36 54 C35 28, 93 28, 92 54 C84 40, 44 40, 36 54 Z" fill="url(#hair_{aid})"/>'
    elif style == "fade":
        hair_svg = f'<path d="M39 50 C40 30, 88 30, 89 50 C82 40, 46 40, 39 50 Z" fill="url(#hair_{aid})"/>'
    elif style == "ponytail":
        hair_svg = f'<circle cx="96" cy="48" r="11" fill="url(#hair_{aid})"/>' \
                   f'<path d="M34 54 C34 26, 94 26, 94 54 C84 39, 44 39, 34 54 Z" fill="url(#hair_{aid})"/>'
    elif style == "bun":
        hair_svg = f'<circle cx="64" cy="22" r="12" fill="url(#hair_{aid})"/>' \
                   f'<path d="M34 54 C34 26, 94 26, 94 54 C82 38, 46 38, 34 54 Z" fill="url(#hair_{aid})"/>'
    elif style == "curly":
        hair_svg = f'<circle cx="44" cy="36" r="11" fill="url(#hair_{aid})"/><circle cx="56" cy="30" r="12" fill="url(#hair_{aid})"/>' \
                   f'<circle cx="72" cy="30" r="12" fill="url(#hair_{aid})"/><circle cx="84" cy="36" r="11" fill="url(#hair_{aid})"/>'
    elif style == "twists":
        hair_svg = f'<path d="M34 54 C32 24, 96 24, 94 54" fill="url(#hair_{aid})"/>' \
                   f'<circle cx="42" cy="32" r="6" fill="url(#hair_{aid})"/><circle cx="53" cy="27" r="6" fill="url(#hair_{aid})"/>' \
                   f'<circle cx="64" cy="25" r="6" fill="url(#hair_{aid})"/><circle cx="75" cy="27" r="6" fill="url(#hair_{aid})"/><circle cx="86" cy="32" r="6" fill="url(#hair_{aid})"/>'
    elif style == "puffs":
        hair_svg = f'<circle cx="32" cy="34" r="13" fill="url(#hair_{aid})"/><circle cx="96" cy="34" r="13" fill="url(#hair_{aid})"/>' \
                   f'<path d="M36 52 C38 28, 90 28, 92 52 C82 40, 46 40, 36 52 Z" fill="url(#hair_{aid})"/>'
    elif style == "braid":
        hair_svg = f'<path d="M34 56 C34 24, 94 24, 94 56 L92 66 C82 42, 46 42, 36 66 Z" fill="url(#hair_{aid})"/>' \
                   f'<rect x="88" y="60" width="9" height="30" rx="4.5" fill="url(#hair_{aid})"/>'
    elif style == "braids":
        hair_svg = f'<path d="M34 54 C34 26, 94 26, 94 54" fill="url(#hair_{aid})"/>' \
                   f'<rect x="30" y="48" width="7" height="34" rx="3.5" fill="url(#hair_{aid})"/>' \
                   f'<rect x="91" y="48" width="7" height="34" rx="3.5" fill="url(#hair_{aid})"/>'
    elif style == "locs":
        hair_svg = f'<path d="M32 54 C32 24, 96 24, 96 54" fill="url(#hair_{aid})"/>' \
                   f'<rect x="29" y="48" width="7" height="36" rx="3.5" fill="url(#hair_{aid})"/>' \
                   f'<rect x="35" y="52" width="6" height="30" rx="3" fill="url(#hair_{aid})"/>' \
                   f'<rect x="92" y="48" width="7" height="36" rx="3.5" fill="url(#hair_{aid})"/>' \
                   f'<rect x="87" y="52" width="6" height="30" rx="3" fill="url(#hair_{aid})"/>'
    elif style == "hijab":
        hair_svg = f'<ellipse cx="64" cy="60" rx="34" ry="38" fill="url(#hair_{aid})"/>'

    extra_svg = ""
    if extra == "glasses":
        extra_svg = '<rect x="43" y="53" width="18" height="12" rx="3.5" fill="#ffffff" fill-opacity="0.14" stroke="#1e293b" stroke-width="2.2"/>' \
                    '<rect x="67" y="53" width="18" height="12" rx="3.5" fill="#ffffff" fill-opacity="0.14" stroke="#1e293b" stroke-width="2.2"/>' \
                    '<line x1="61" y1="59" x2="67" y2="59" stroke="#1e293b" stroke-width="2.2"/>' \
                    '<line x1="46" y1="56" x2="50" y2="56" stroke="#ffffff" stroke-width="1.2" stroke-opacity="0.65" stroke-linecap="round"/>' \
                    '<line x1="70" y1="56" x2="74" y2="56" stroke="#ffffff" stroke-width="1.2" stroke-opacity="0.65" stroke-linecap="round"/>'
    elif extra == "cap":
        extra_svg = f'<path d="M34 44 C34 22, 94 22, 94 44 Z" fill="{accent}"/>' \
                    f'<rect x="30" y="41" width="68" height="6" rx="3" fill="{accent}"/>' \
                    f'<ellipse cx="64" cy="30" rx="18" ry="6" fill="#ffffff" fill-opacity="0.15"/>'
    elif extra == "tie":
        extra_svg = f'<polygon points="61,92 67,92 69,116 64,122 59,116" fill="{accent}"/>' \
                    f'<polygon points="62,92 64,92 64,122 61,116" fill="#000000" fill-opacity="0.12"/>'
    elif extra == "beads":
        extra_svg = f'<path d="M44 95 Q64 110 84 95" fill="none" stroke="{accent}" stroke-width="5" stroke-dasharray="6,4" stroke-linecap="round"/>'
    elif extra == "badge":
        extra_svg = f'<circle cx="78" cy="106" r="5" fill="{accent}"/><circle cx="76.5" cy="104.5" r="1.5" fill="#ffffff" fill-opacity="0.6"/>'
    elif extra == "crest":
        extra_svg = f'<circle cx="78" cy="106" r="5" fill="{accent}"/><circle cx="76.5" cy="104.5" r="1.5" fill="#ffffff" fill-opacity="0.6"/>'
    elif extra == "zipper":
        extra_svg = f'<line x1="64" y1="92" x2="64" y2="128" stroke="{accent}" stroke-width="3"/>'
    elif extra == "jersey":
        extra_svg = f'<path d="M48 92 L64 106 L80 92" fill="none" stroke="{accent}" stroke-width="4"/>'
    elif extra == "freckles":
        extra_svg = '<circle cx="48" cy="66" r="1.2" fill="#c98e70" opacity="0.8"/><circle cx="52" cy="68" r="1.1" fill="#c98e70" opacity="0.8"/>' \
                    '<circle cx="76" cy="68" r="1.1" fill="#c98e70" opacity="0.8"/><circle cx="80" cy="66" r="1.2" fill="#c98e70" opacity="0.8"/>'

    face_top = f'<ellipse cx="64" cy="60" rx="25" ry="27" fill="url(#skin_{aid})"/>' if style == "hijab" else ''
    head_svg = face_top if style == "hijab" else f'<ellipse cx="64" cy="60" rx="26" ry="28" fill="url(#skin_{aid})"/>'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <clipPath id="clip_{aid}"><circle cx="64" cy="64" r="62"/></clipPath>
    <radialGradient id="bg_{aid}" cx="35%" cy="25%" r="80%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.28"/>
      <stop offset="45%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="#0f172a" stop-opacity="0.38"/>
    </radialGradient>
    <radialGradient id="skin_{aid}" cx="38%" cy="32%" r="72%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.24"/>
      <stop offset="45%" stop-color="{skin}"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.22"/>
    </radialGradient>
    <linearGradient id="hair_{aid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.18"/>
      <stop offset="40%" stop-color="{hair}"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.4"/>
    </linearGradient>
    <linearGradient id="shirt_{aid}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.18"/>
      <stop offset="45%" stop-color="{shirt}"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.35"/>
    </linearGradient>
    <radialGradient id="cheek_{aid}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fb7185" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#fb7185" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <g clip-path="url(#clip_{aid})">
    <rect width="128" height="128" fill="{bg}"/>
    <rect width="128" height="128" fill="url(#bg_{aid})"/>
    <!-- Shoulders / Uniform with soft gradient -->
    <circle cx="64" cy="118" r="44" fill="{shirt}"/>
    <circle cx="64" cy="118" r="44" fill="url(#shirt_{aid})"/>
    <!-- Neck with chin shadow -->
    <rect x="55" y="80" width="18" height="16" rx="6" fill="{skin}"/>
    <ellipse cx="64" cy="84" rx="10" ry="5" fill="#000000" opacity="0.18"/>
    {hair_svg if style == "hijab" else ""}
    <!-- Ears -->
    {"" if style == "hijab" else f'<ellipse cx="38" cy="60" rx="4.5" ry="7" fill="{skin}"/><ellipse cx="90" cy="60" rx="4.5" ry="7" fill="{skin}"/>'}
    <!-- Head with 3D radial shading -->
    <ellipse cx="64" cy="60" rx="26" ry="28" fill="{skin}"/>
    {head_svg}
    {"" if style == "hijab" else hair_svg}
    <!-- Subtle cheek warmth -->
    <ellipse cx="47" cy="66" rx="7" ry="4.5" fill="url(#cheek_{aid})"/>
    <ellipse cx="81" cy="66" rx="7" ry="4.5" fill="url(#cheek_{aid})"/>
    <!-- Eyebrows -->
    <path d="M47 51 Q53 48 59 51" fill="none" stroke="{hair}" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>
    <path d="M69 51 Q75 48 81 51" fill="none" stroke="{hair}" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>
    <!-- Layered eyes with sclera, iris, pupil, and catchlight -->
    <ellipse cx="53" cy="59" rx="4.2" ry="3.2" fill="#f8fafc"/>
    <ellipse cx="75" cy="59" rx="4.2" ry="3.2" fill="#f8fafc"/>
    <circle cx="53" cy="59" r="2.6" fill="#2d1a12"/>
    <circle cx="75" cy="59" r="2.6" fill="#2d1a12"/>
    <circle cx="53" cy="59" r="1.4" fill="#0f172a"/>
    <circle cx="75" cy="59" r="1.4" fill="#0f172a"/>
    <circle cx="54.2" cy="57.8" r="0.9" fill="#ffffff"/>
    <circle cx="76.2" cy="57.8" r="0.9" fill="#ffffff"/>
    <!-- Subtle nose bridge & tip -->
    <path d="M64 59 Q66 65 63.5 67 Q62 67.5 64.5 67.8" fill="none" stroke="#000000" stroke-opacity="0.22" stroke-width="1.6" stroke-linecap="round"/>
    <!-- Soft shaded smile -->
    <path d="M55 72 Q64 80 73 72" fill="none" stroke="#3b2314" stroke-width="2.4" stroke-linecap="round"/>
    <path d="M57 73.5 Q64 78.5 71 73.5" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2" stroke-linecap="round"/>
    {extra_svg}
  </g>
  <circle cx="64" cy="64" r="62" fill="none" stroke="#ffffff" stroke-width="3.5" opacity="0.55"/>
</svg>
'''


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for av in AVATARS:
            svg_path = os.path.join(OUT_DIR, av["file"])
            svg_content = make_svg(av)
            with open(svg_path, "w", encoding="utf-8") as f:
                f.write(svg_content)
            zf.write(svg_path, arcname=os.path.join("avatars", av["file"]))

    print(f"Generated {len(AVATARS)} avatars in: {OUT_DIR}")
    print(f"Packaged ZIP file created at   : {ZIP_PATH}")


if __name__ == "__main__":
    main()