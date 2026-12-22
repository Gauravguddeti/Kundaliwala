"""North Indian diamond Kundali SVG generator matching the printed Marathi reference layout."""
from __future__ import annotations

from html import escape
from typing import Any

from app.engine.constants import PLANET_NAMES

# Canvas dimensions (matches rectangular printed proportions in reference photos)
W = 480.0
H = 260.0

# Rashi number positions for houses 1..12 (counter-clockwise from top center diamond)
RASHI_NUM_POS = {
    1: (W * 0.50, H * 0.44),
    2: (W * 0.25, H * 0.21),
    3: (W * 0.20, H * 0.27),
    4: (W * 0.45, H * 0.52),
    5: (W * 0.20, H * 0.77),
    6: (W * 0.25, H * 0.83),
    7: (W * 0.50, H * 0.60),
    8: (W * 0.75, H * 0.83),
    9: (W * 0.80, H * 0.77),
    10: (W * 0.55, H * 0.52),
    11: (W * 0.80, H * 0.27),
    12: (W * 0.75, H * 0.21),
}

# Planet label box centers for houses 1..12
HOUSE_CENTER = {
    1: (W * 0.50, H * 0.24),
    2: (W * 0.25, H * 0.095),
    3: (W * 0.085, H * 0.25),
    4: (W * 0.25, H * 0.50),
    5: (W * 0.085, H * 0.75),
    6: (W * 0.25, H * 0.905),
    7: (W * 0.50, H * 0.76),
    8: (W * 0.75, H * 0.905),
    9: (W * 0.915, H * 0.75),
    10: (W * 0.75, H * 0.50),
    11: (W * 0.915, H * 0.25),
    12: (W * 0.75, H * 0.095),
}

# Compact English abbreviations for clean fit inside narrow triangles
EN_SHORT = {
    "Asc": "Asc",
    "Sun": "Su",
    "Moon": "Mo",
    "Mars": "Ma",
    "Mercury": "Me",
    "Jupiter": "Ju",
    "Venus": "Ve",
    "Saturn": "Sa",
    "Rahu": "Ra",
    "Ketu": "Ke",
    "Uranus": "Ur",
    "Neptune": "Ne",
    "Pluto": "Pl",
}

# Horizontal packing for top/bottom narrow triangles (houses 2, 6, 8, 12)
HORIZONTAL_HOUSES = {2, 6, 8, 12}
DIAMOND_HOUSES = {1, 4, 7, 10}


def _lotus_icon(x: float, y: float, size: float = 9.0) -> str:
    """Minimal clean flower/lotus badge matching Pushkar Navamsa mark on Page 5."""
    s = size
    return (
        f'<g transform="translate({x:.1f},{y:.1f})" class="pushkar-mark" aria-label="Pushkar Navamsa">'
        f'<path d="M0,{s*0.35:.1f} C{-s*0.55:.1f},{-s*0.05:.1f} {-s*0.5:.1f},{-s*0.55:.1f} 0,{-s*0.65:.1f} '
        f'C{s*0.5:.1f},{-s*0.55:.1f} {s*0.55:.1f},{-s*0.05:.1f} 0,{s*0.35:.1f} Z" '
        f'fill="#1f2937" fill-opacity="0.72"/>'
        f'<path d="M{-s*0.2:.1f},{s*0.3:.1f} C{-s*0.85:.1f},{s*0.15:.1f} {-s*0.95:.1f},{-s*0.25:.1f} {-s*0.45:.1f},{-s*0.3:.1f}" '
        f'fill="none" stroke="#1f2937" stroke-width="1"/>'
        f'<path d="M{s*0.2:.1f},{s*0.3:.1f} C{s*0.85:.1f},{s*0.15:.1f} {s*0.95:.1f},{-s*0.25:.1f} {s*0.45:.1f},{-s*0.3:.1f}" '
        f'fill="none" stroke="#1f2937" stroke-width="1"/>'
        f'</g>'
    )


def render_north_indian_chart_svg(
    houses: list[dict[str, Any]],
    body_map: dict[str, dict[str, Any]],
    title: str,
    lang: str = "mr",
    chart_mode: str = "plain",  # "lagna" | "navamsa" | "plain"
) -> str:
    """Return an inline SVG string for a North Indian diamond chart."""
    parts: list[str] = [
        f'<svg class="kundali-svg" viewBox="0 0 {W:.0f} {H:.0f}" role="img" '
        f'aria-label="{escape(title)}" xmlns="http://www.w3.org/2000/svg">',
        f'<title>{escape(title)}</title>',
        # Double outer frame matching reference photos
        f'<rect x="1.5" y="1.5" width="{W-3:.1f}" height="{H-3:.1f}" fill="#ffffff" stroke="#1f2937" stroke-width="1.3"/>',
        f'<rect x="4.5" y="4.5" width="{W-9:.1f}" height="{H-9:.1f}" fill="none" stroke="#1f2937" stroke-width="0.9"/>',
        # Diagonals
        f'<line x1="4.5" y1="4.5" x2="{W-4.5:.1f}" y2="{H-4.5:.1f}" stroke="#1f2937" stroke-width="0.9"/>',
        f'<line x1="{W-4.5:.1f}" y1="4.5" x2="4.5" y2="{H-4.5:.1f}" stroke="#1f2937" stroke-width="0.9"/>',
        # Inner diamond
        f'<polygon points="{W/2:.1f},4.5 {W-4.5:.1f},{H/2:.1f} {W/2:.1f},{H-4.5:.1f} 4.5,{H/2:.1f}" '
        f'fill="none" stroke="#1f2937" stroke-width="0.9"/>',
    ]

    for h_obj in houses:
        h = int(h_obj["house"])
        rx, ry = RASHI_NUM_POS[h]
        parts.append(
            f'<text x="{rx:.1f}" y="{ry:.1f}" text-anchor="middle" dominant-baseline="middle" '
            f'class="svg-rashi-num">{h_obj["rashi_num"]}</text>'
        )

        keys = list(h_obj.get("bodies", []))
        if not keys:
            continue
        cx, cy = HOUSE_CENTER[h]
        n = len(keys)

        if h in DIAMOND_HOUSES and n >= 4:
            # Clean 2-column grid inside the spacious central diamond so 4-9 bodies never overlap
            # Keep generous clearance from the inner rashi number
            cols = 2
            rows = (n + 1) // 2
            col_dx = 68.0 if chart_mode == "lagna" else 56.0
            row_dy = 22.0 if chart_mode == "lagna" else 19.0
            cy_adj = cy
            if h == 1:
                cy_adj = min(cy, H * 0.25)
            elif h == 7:
                cy_adj = max(cy, H * 0.75)
            # Adjust vertical step gently if 4+ rows (7-8 planets in one house)
            if rows >= 4:
                row_dy = 17.0
            start_y = cy_adj - row_dy * (rows - 1) / 2.0
            for i, key in enumerate(keys):
                r_idx = i // cols
                c_idx = i % cols
                items_in_row = min(cols, n - r_idx * cols)
                if items_in_row == 1:
                    px = cx
                else:
                    px = cx + (-0.5 if c_idx == 0 else 0.5) * col_dx
                py = start_y + r_idx * row_dy
                parts.append(_render_planet_label(key, px, py, body_map.get(key, {}), lang, chart_mode))
        elif h in HORIZONTAL_HOUSES and n > 1:
            if n <= 3:
                # Single horizontal row across the wide top/bottom triangle base
                span = min(190.0, 56.0 * (n - 1)) if chart_mode != "lagna" else min(200.0, 64.0 * (n - 1))
                if chart_mode == "navamsa" and n >= 3:
                    span = min(158.0, 52.0 * (n - 1))
                step = span / max(n - 1, 1)
                start_x = cx - span / 2.0
                for i, key in enumerate(keys):
                    px = start_x + i * step
                    parts.append(_render_planet_label(key, px, cy, body_map.get(key, {}), lang, chart_mode))
            else:
                # Wrap 4+ bodies into 2 neat rows inside top/bottom triangle
                row1 = keys[:3]
                row2 = keys[3:]
                dy = 16.0 if h in (2, 12) else -16.0
                for r_idx, row_keys in enumerate((row1, row2)):
                    m = len(row_keys)
                    span = min(176.0 if r_idx == 0 else 110.0, 56.0 * max(m - 1, 0))
                    step = span / max(m - 1, 1) if m > 1 else 0.0
                    sx = cx - span / 2.0
                    py = (cy - 4.0) + r_idx * dy if h in (2, 12) else (cy + 4.0) + r_idx * dy
                    for i, key in enumerate(row_keys):
                        px = sx + i * step
                        parts.append(_render_planet_label(key, px, py, body_map.get(key, {}), lang, chart_mode))
        else:
            # Stack vertically inside diamonds (<=3 bodies) and side triangles
            line_h = 20.0 if chart_mode == "lagna" and n <= 3 else (18.0 if n <= 3 else (15.5 if n == 4 else 13.5))
            start_y = cy - line_h * (n - 1) / 2.0
            for i, key in enumerate(keys):
                py = start_y + i * line_h
                parts.append(_render_planet_label(key, cx, py, body_map.get(key, {}), lang, chart_mode))

    parts.append("</svg>")
    return "".join(parts)


def _render_planet_label(
    key: str,
    x: float,
    y: float,
    rec: dict[str, Any],
    lang: str,
    chart_mode: str,
) -> str:
    pinfo = PLANET_NAMES.get(key, {"mr_short": key, "en": key})
    base = pinfo["mr_short"] if lang == "mr" else EN_SHORT.get(key, key)
    is_retro = bool(rec.get("retrograde")) and key not in ("Asc",)
    prefix = "+" if (chart_mode == "lagna" and rec.get("chalit_shifted")) else ""
    retro_suffix = ""
    if is_retro and key not in ("Rahu", "Ketu"):
        retro_suffix = "(व)" if lang == "mr" else "(R)"

    if chart_mode == "lagna" and rec:
        deg_str = f'{rec.get("deg", 0):02d}'
        nav_num = str(rec.get("navamsa_rashi_num", ""))
        main_txt = prefix + base + retro_suffix
        # Use explicit y coordinates for degree superscript & navamsa subscript so lines never collide
        dx_num = max(14.0, len(main_txt) * (4.0 if lang == "mr" else 3.6) + 2.0)
        return (
            f'<g class="svg-lagna-item">'
            f'<text x="{x-6:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="middle" '
            f'class="svg-planet{" svg-retro" if is_retro else ""}">{escape(main_txt)}</text>'
            f'<text x="{x-6+dx_num:.1f}" y="{y-4.5:.1f}" text-anchor="start" dominant-baseline="middle" '
            f'font-size="7.5" fill="#111827">{deg_str}</text>'
            f'<text x="{x-6+dx_num:.1f}" y="{y+4.5:.1f}" text-anchor="start" dominant-baseline="middle" '
            f'font-size="7.2" fill="#4b5563">{nav_num}</text>'
            f'</g>'
        )

    if chart_mode == "navamsa" and rec and rec.get("pushkar_navamsa") and key != "Asc":
        text_el = (
            f'<text x="{x-8:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="middle" '
            f'class="svg-planet{" svg-retro" if is_retro else ""}">'
            f'{escape(base)}{escape(retro_suffix)}</text>'
        )
        offset_x = 18.0 if lang == "mr" else 14.0
        return text_el + _lotus_icon(x + offset_x, y, size=7.5)

    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="middle" '
        f'class="svg-planet{" svg-retro" if is_retro else ""}">'
        f'{escape(base)}{escape(retro_suffix)}</text>'
    )
