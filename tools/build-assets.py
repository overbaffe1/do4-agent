#!/usr/bin/env python3
"""Собрать SVG-графику витрины do4-agent.

Все изображения строятся из кода, без сторонних ассетов и без сети.
Если в окружении есть node и @resvg/resvg-js, заодно обновляется
social-preview.png — PNG-версия карточки для GitHub.
Цвета заданы CSS-переменными: GitHub показывает SVG как картинку, поэтому
тёмная тема и уменьшенное движение работают прямо в файле.

    python tools/build-assets.py            # только SVG
    node tools/render-png.mjs               # опционально: превью и social-preview.png
"""

from __future__ import annotations

import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".github" / "assets"

# Палитра мастерской: пергамент, латунь, фиолет, тушь.
LIGHT = {
    "bg": "#F6EFE2",
    "bg-2": "#EDE2CE",
    "bg-card": "#EFE5D4",
    "ink": "#221418",
    "ink-soft": "#5A454B",
    "muted": "#7C656A",
    "brass": "#8F5B14",
    "brass-hi": "#B8791F",
    "brass-faint": "rgba(143, 91, 20, 0.16)",
    "violet": "#6D28D9",
    "violet-hi": "#7C3AED",
    "violet-faint": "rgba(109, 40, 217, 0.13)",
    "crimson": "#9F1D35",
    "crimson-faint": "rgba(159, 29, 53, 0.12)",
    "teal": "#0F6E66",
    "teal-faint": "rgba(15, 110, 102, 0.12)",
    "line": "rgba(34, 20, 24, 0.14)",
    "line-strong": "rgba(143, 91, 20, 0.36)",
    "grid": "rgba(34, 20, 24, 0.05)",
    "crys-a": "#E3B663",
    "crys-b": "#C2882E",
    "crys-c": "rgba(124, 58, 237, 0.86)",
    "crys-d": "rgba(91, 33, 182, 0.94)",
    "node": "#FFFBEB",
}

DARK = {
    "bg": "#0E080D",
    "bg-2": "#180E16",
    "bg-card": "#160D15",
    "ink": "#F8F0E3",
    "ink-soft": "#CBBAB8",
    "muted": "#968186",
    "brass": "#E6BC6A",
    "brass-hi": "#F7D78E",
    "brass-faint": "rgba(230, 188, 106, 0.16)",
    "violet": "#B48EFF",
    "violet-hi": "#D1B8FF",
    "violet-faint": "rgba(180, 142, 255, 0.16)",
    "crimson": "#F26B83",
    "crimson-faint": "rgba(242, 107, 131, 0.14)",
    "teal": "#57D1C4",
    "teal-faint": "rgba(87, 209, 196, 0.12)",
    "line": "rgba(248, 240, 227, 0.12)",
    "line-strong": "rgba(230, 188, 106, 0.34)",
    "grid": "rgba(248, 240, 227, 0.045)",
    "crys-a": "rgba(232, 194, 122, 0.92)",
    "crys-b": "rgba(185, 128, 44, 0.94)",
    "crys-c": "rgba(109, 55, 184, 0.84)",
    "crys-d": "rgba(70, 32, 125, 0.9)",
    "node": "#FFF7E0",
}

SERIF = "Georgia, 'Times New Roman', 'DejaVu Serif', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'DejaVu Sans', sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, 'DejaVu Sans Mono', monospace"


DARK_ONLY = False


def theme_block() -> str:
    light = "".join(f"    --{k}: {v};\n" for k, v in LIGHT.items())
    dark = "".join(f"      --{k}: {v};\n" for k, v in DARK.items())
    if DARK_ONLY:
        return "  :root {\n" + dark.replace("      ", "    ") + "  }\n"
    return (
        "  :root {\n"
        f"{light}"
        "  }\n"
        "  @media (prefers-color-scheme: dark) {\n"
        "    :root {\n"
        f"{dark}"
        "    }\n"
        "  }\n"
    )


def doc(width: int, height: int, label: str, body: str, extra_css: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{label}">\n'
        f"  <style>\n{theme_block()}{extra_css}  </style>\n"
        f"{body}</svg>\n"
    )


def ticks(cx: float, cy: float, r_in: float, r_out: float, count: int, major_every: int = 5) -> str:
    parts = []
    for i in range(count):
        angle = 2 * math.pi * i / count - math.pi / 2
        major = i % major_every == 0
        inner = r_in - (5.5 if major else 0)
        x1, y1 = cx + inner * math.cos(angle), cy + inner * math.sin(angle)
        x2, y2 = cx + r_out * math.cos(angle), cy + r_out * math.sin(angle)
        color = "var(--brass)" if major else "var(--muted)"
        width = 1.15 if major else 0.7
        parts.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
        )
    return "\n      ".join(parts)


def crystal(cx: float, cy: float, rx: float, ry: float, uid: str) -> str:
    """Гранёный кристалл: латунь сверху, фиолет снизу."""
    return f"""
    <g transform="translate({cx}, {cy})">
      <circle r="{ry * 1.42:.1f}" fill="url(#glow-{uid})"/>
      <polygon points="0,{-ry:.1f} {rx:.1f},{-ry * 0.26:.1f} {rx * 0.66:.1f},{ry * 0.78:.1f} {-rx * 0.66:.1f},{ry * 0.78:.1f} {-rx:.1f},{-ry * 0.26:.1f}"
               fill="url(#facet-{uid})" stroke="var(--brass-hi)" stroke-width="0.9" stroke-linejoin="round"/>
      <path d="M 0,{-ry:.1f} L 0,{ry * 0.78:.1f}" stroke="var(--node)" stroke-opacity="0.55" stroke-width="0.8"/>
      <path d="M {-rx:.1f},{-ry * 0.26:.1f} L 0,{-ry * 0.06:.1f} L {rx:.1f},{-ry * 0.26:.1f}"
            fill="none" stroke="var(--node)" stroke-opacity="0.45" stroke-width="0.8"/>
      <path d="M 0,{-ry * 0.06:.1f} L {-rx * 0.66:.1f},{ry * 0.78:.1f} M 0,{-ry * 0.06:.1f} L {rx * 0.66:.1f},{ry * 0.78:.1f}"
            fill="none" stroke="var(--node)" stroke-opacity="0.28" stroke-width="0.7"/>
      <circle cx="0" cy="{-ry * 0.06:.1f}" r="1.7" fill="var(--node)" fill-opacity="0.9"/>
    </g>"""


def crystal_defs(uid: str) -> str:
    return f"""
    <radialGradient id="glow-{uid}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="var(--crys-a)" stop-opacity="0.34"/>
      <stop offset="62%" stop-color="var(--crys-c)" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="var(--crys-d)" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="facet-{uid}" x1="0" y1="0" x2="0.85" y2="1">
      <stop offset="0%" stop-color="var(--crys-a)"/>
      <stop offset="42%" stop-color="var(--crys-b)"/>
      <stop offset="43%" stop-color="var(--crys-c)"/>
      <stop offset="100%" stop-color="var(--crys-d)"/>
    </linearGradient>"""


def frame(width: int, height: int, inset: int = 20) -> str:
    """Тонкая гравированная рамка с угловыми засечками."""
    w, h = width - 2 * inset, height - 2 * inset
    corners = []
    for x, y, sx, sy in (
        (inset + 12, inset + 12, 1, 1),
        (width - inset - 12, inset + 12, -1, 1),
        (inset + 12, height - inset - 12, 1, -1),
        (width - inset - 12, height - inset - 12, -1, -1),
    ):
        corners.append(
            f'<path d="M {x},{y + 9 * sy} L {x},{y} L {x + 9 * sx},{y}" fill="none" '
            f'stroke="var(--brass)" stroke-width="1" stroke-opacity="0.7"/>'
        )
    return f"""
  <rect x="{inset}" y="{inset}" width="{w}" height="{h}" rx="16" fill="url(#wash)" stroke="var(--line-strong)" stroke-width="1.1"/>
  <rect x="{inset + 7}" y="{inset + 7}" width="{w - 14}" height="{h - 14}" rx="11" fill="none" stroke="var(--line)" stroke-width="0.8"/>
  {"".join(corners)}"""


def wash_defs() -> str:
    return """
    <radialGradient id="wash" cx="18%" cy="12%" r="110%">
      <stop offset="0%" stop-color="var(--bg-card)"/>
      <stop offset="58%" stop-color="var(--bg)"/>
      <stop offset="100%" stop-color="var(--bg-2)"/>
    </radialGradient>
    <pattern id="graticule" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M 32 0 L 0 0 0 32" fill="none" stroke="var(--grid)" stroke-width="1"/>
    </pattern>"""


def dial(cx: float, cy: float, r: float, uid: str, labels: bool = True) -> str:
    """Астролябия набора: кольца, засечки, орбиты, кристалл."""
    inner = r * 0.69
    parts = [
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--brass)" stroke-width="1.2" stroke-opacity="0.9"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{r - 7}" fill="none" stroke="var(--line)" stroke-width="0.8"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{r - 9}" fill="none" stroke="var(--line-strong)" stroke-width="0.7" stroke-dasharray="1 5"/>',
        ticks(cx, cy, r - 10, r - 1.5, 72, 6),
        f'<circle cx="{cx}" cy="{cy}" r="{inner + 16}" fill="none" stroke="var(--violet)" stroke-width="0.9" stroke-opacity="0.55" stroke-dasharray="3 6"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{inner}" fill="none" stroke="var(--line)" stroke-width="0.8"/>',
        # Орбиты с узлами.
        f'<g transform="translate({cx}, {cy})">',
        f'  <g class="orbit orbit-a"><circle r="{r - 3}" fill="none" stroke="var(--brass)" stroke-opacity="0.28" stroke-width="0.7"/>'
        f'<circle cx="0" cy="{-(r - 3)}" r="3.1" fill="var(--brass-hi)"/></g>',
        f'  <g class="orbit orbit-b"><circle r="{inner + 30}" fill="none" stroke="var(--violet)" stroke-opacity="0.3" stroke-width="0.7" stroke-dasharray="2 7"/>'
        f'<circle cx="{inner + 30}" cy="0" r="2.5" fill="var(--violet-hi)"/></g>',
        "</g>",
        crystal(cx, cy, r * 0.19, r * 0.255, uid),
    ]
    if labels:
        cap_w, cap_h = r * 0.72, 24
        cap_y = cy + r * 0.66
        parts += [
            f'<rect x="{cx - cap_w / 2:.1f}" y="{cap_y:.1f}" width="{cap_w:.1f}" height="{cap_h}" rx="{cap_h / 2}" '
            f'fill="var(--bg-card)" stroke="var(--line-strong)" stroke-width="0.8"/>',
            f'<text x="{cx}" y="{cap_y + 15.6:.1f}" text-anchor="middle" font-family="{MONO}" font-size="9.6" '
            f'letter-spacing="0.9" fill="var(--brass)">ПАУЗА 240–300 с</text>',
        ]
    return "\n    ".join(parts)


MOTION_CSS = """  @media (prefers-reduced-motion: no-preference) {
    .orbit-a { animation: spin 96s linear infinite; }
    .orbit-b { animation: spin 64s linear infinite reverse; }
    .pulse { animation: pulse 7s ease-in-out infinite; }
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes pulse { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
"""


def banner(width: int, height: int, compact: bool, motion: bool, uid: str) -> str:
    css = MOTION_CSS if motion else ""
    body = [
        f'<rect width="{width}" height="{height}" fill="var(--bg)"/>',
        f'<rect x="20" y="20" width="{width - 40}" height="{height - 40}" rx="16" fill="url(#graticule)" opacity="0.7"/>',
    ]
    body.append(frame(width, height))

    if compact:
        cx, cy, r = width / 2, 430, 116
        body.append(dial(cx, cy, r, uid))
        body += [
            f'<text x="{width / 2}" y="96" text-anchor="middle" font-family="{MONO}" font-size="10.4" '
            f'letter-spacing="2.1" fill="var(--brass)">DO4 · MOODLE PSKGU</text>',
            f'<text x="{width / 2}" y="164" text-anchor="middle" font-family="{SERIF}" font-size="52" '
            f'font-weight="700" letter-spacing="-1" fill="var(--ink)">do4-agent</text>',
            f'<text x="{width / 2}" y="204" text-anchor="middle" font-family="{SERIF}" font-size="19" '
            f'font-style="italic" fill="var(--ink-soft)">инструкции и инструменты</text>',
            f'<text x="{width / 2}" y="230" text-anchor="middle" font-family="{SERIF}" font-size="19" '
            f'font-style="italic" fill="var(--ink-soft)">для курсов do4.pskgu.ru</text>',
            f'<path d="M {width / 2 - 84},264 L {width / 2 + 84},264" stroke="var(--line-strong)" stroke-width="1"/>',
            f'<text x="{width / 2}" y="296" text-anchor="middle" font-family="{MONO}" font-size="9.8" '
            f'letter-spacing="1.5" fill="var(--muted)">ЧТЕНИЕ · ПЛАН · START · FILL · FINISH</text>',
            f'<text x="{width / 2}" y="316" text-anchor="middle" font-family="{MONO}" font-size="9.8" '
            f'letter-spacing="1.5" fill="var(--brass)">ТОЛЬКО ПО РАЗРЕШЕНИЮ</text>',
            f'<text x="{width / 2}" y="{height - 42}" text-anchor="middle" font-family="{MONO}" font-size="8.6" '
            f'letter-spacing="1.2" fill="var(--muted)">PYTHON 3.10+ · COOKIE ВНЕ РЕПОЗИТОРИЯ</text>',
        ]
    else:
        body.append(dial(1012, 222, 150, uid))
        body += [
            f'<text x="72" y="104" font-family="{MONO}" font-size="11.4" letter-spacing="2.3" '
            f'fill="var(--brass)">DO4 · MOODLE PSKGU · AGENT TOOLKIT</text>',
            f'<text x="70" y="188" font-family="{SERIF}" font-size="78" font-weight="700" '
            f'letter-spacing="-1.6" fill="var(--ink)">do4-agent</text>',
            f'<text x="72" y="236" font-family="{SERIF}" font-size="24" font-style="italic" '
            f'fill="var(--ink-soft)">инструкции и Python-инструменты</text>',
            f'<text x="72" y="266" font-family="{SERIF}" font-size="24" font-style="italic" '
            f'fill="var(--ink-soft)">для курсов Moodle do4.pskgu.ru</text>',
            '<path d="M 72,292 L 292,292" stroke="var(--line-strong)" stroke-width="1.1"/>',
            f'<text x="72" y="322" font-family="{MONO}" font-size="10.4" letter-spacing="1.6" '
            f'fill="var(--muted)">ЧТЕНИЕ · СНИМОК · ПЛАН · ПРОВЕРКА ФОРМАТА</text>',
            f'<text x="72" y="344" font-family="{MONO}" font-size="10.4" letter-spacing="1.6" '
            f'fill="var(--brass)">START · FILL · FINISH — ТОЛЬКО ПО РАЗРЕШЕНИЮ</text>',
            f'<text x="72" y="392" font-family="{MONO}" font-size="9.4" letter-spacing="1.1" '
            f'fill="var(--muted)">PYTHON 3.10+ · COOKIE ВНЕ РЕПОЗИТОРИЯ · 30 ТЕСТОВ НА МАКЕТЕ</text>',
        ]
        # Подписи-выноски вокруг астролябии.
        body += [
            f'<g font-family="{MONO}" font-size="9.2" letter-spacing="1.3" fill="var(--muted)">'
            f'<text x="820" y="86">VIEW</text>'
            f'<text x="1136" y="118">SNAPSHOT</text>'
            f'<text x="838" y="376">FINISH</text>'
            "</g>",
            '<g stroke="var(--line-strong)" stroke-width="0.8">'
            '<path d="M 846,90 L 902,104"/><path d="M 1134,122 L 1092,140"/><path d="M 862,372 L 914,352"/>'
            "</g>",
        ]

    defs = wash_defs() + crystal_defs(uid)
    body.insert(0, f"<defs>{defs}</defs>")
    label = "do4-agent — набор инструкций и Python-инструментов для курсов Moodle do4.pskgu.ru"
    return doc(width, height, label, "\n  ".join(body), css)


def pipeline_plate(x, y, w, h, code, caption, accent, dashed=False) -> str:
    dash = ' stroke-dasharray="4 4"' if dashed else ""
    return f"""
    <g transform="translate({x}, {y})">
      <rect width="{w}" height="{h}" rx="12" fill="var(--bg-card)" stroke="var(--line-strong)" stroke-width="1"{dash}/>
      <rect x="0.5" y="0.5" width="{w - 1}" height="12" rx="11.5" fill="{accent}" opacity="0.16"/>
      <text x="16" y="34" font-family="{MONO}" font-size="13.4" font-weight="700" fill="var(--ink)">{code}</text>
      <text x="16" y="58" font-family="{SANS}" font-size="11.4" fill="var(--muted)">{caption[0]}</text>
      <text x="16" y="75" font-family="{SANS}" font-size="11.4" fill="var(--muted)">{caption[1]}</text>
    </g>"""


def pipeline_wide() -> str:
    w, h = 1280, 320
    plates = [
        ("view", ("страница курса,", "раздела, теста"), "var(--brass)"),
        ("snapshot", ("вопросы открытой", "попытки (GET)"), "var(--brass)"),
        ("plan", ("черновик ответов", "с обоснованием"), "var(--teal)"),
        ("check-plan", ("формат, дырки,", "пауза 240–300 с"), "var(--teal)"),
        ("start / fill", ("попытка и ответы", "по флагу"), "var(--violet)"),
        ("finish", ("отправка один раз,", "проверка review"), "var(--crimson)"),
    ]
    body = [f'<rect width="{w}" height="{h}" fill="var(--bg)"/>', f"<defs>{wash_defs()}</defs>"]
    body.append(frame(w, h, 16))
    x0, y0, pw, ph, gap = 30, 104, 182, 88, 20
    for i, (code, caption, accent) in enumerate(plates):
        x = x0 + i * (pw + gap)
        body.append(pipeline_plate(x, y0, pw, ph, code, caption, accent, dashed=i >= 5))
        if i < len(plates) - 1:
            ax = x + pw + 2
            body.append(
                f'<path d="M {ax},{y0 + ph / 2} L {ax + gap - 6},{y0 + ph / 2}" stroke="var(--ink-soft)" '
                f'stroke-width="1.1" stroke-dasharray="3 4" marker-end="url(#arrow)"/>'
            )
    # Граница: чтение и локальные файлы слева, POST-действия справа.
    bx = x0 + 4 * (pw + gap) - gap / 2
    body += [
        f'<path d="M {bx},{y0 - 24} L {bx},{y0 + ph + 24}" stroke="var(--crimson)" stroke-width="1" stroke-dasharray="5 5" opacity="0.75"/>',
        f'<text x="{bx - 8}" y="{y0 - 30}" text-anchor="end" font-family="{MONO}" font-size="9" letter-spacing="1.3" fill="var(--teal)">БЕЗ ЗАПИСИ</text>',
        f'<text x="{bx + 8}" y="{y0 - 30}" font-family="{MONO}" font-size="9" letter-spacing="1.3" fill="var(--crimson)">POST · НУЖЕН ФЛАГ</text>',
        f'<text x="{w / 2}" y="60" text-anchor="middle" font-family="{MONO}" font-size="10.2" letter-spacing="2.2" fill="var(--brass)">МАРШРУТ РАБОТЫ · СЛЕВА НАПРАВО</text>',
    ]
    left_x, left_w = x0, 4 * (pw + gap) - gap
    body += [
        f'<path d="M {left_x},{y0 + ph + 26} L {left_x},{y0 + ph + 36} L {left_x + left_w},{y0 + ph + 36} L {left_x + left_w},{y0 + ph + 26}" fill="none" stroke="var(--teal)" stroke-width="1"/>',
        f'<text x="{left_x + left_w / 2}" y="{y0 + ph + 56}" text-anchor="middle" font-family="{MONO}" font-size="9.6" letter-spacing="1.4" fill="var(--teal)">ТОЛЬКО ЧТЕНИЕ И ЛОКАЛЬНЫЕ ФАЙЛЫ</text>',
        f'<text x="{bx + (w - bx - 24) / 2}" y="{y0 + ph + 56}" text-anchor="middle" font-family="{MONO}" font-size="9.6" letter-spacing="1.4" fill="var(--crimson)">МЕНЯЮТ MOODLE</text>',
        f'<text x="{w / 2}" y="{h - 26}" text-anchor="middle" font-family="{MONO}" font-size="9.2" letter-spacing="1.2" fill="var(--muted)">ПАУЗА 240–300 с ПЕРЕД ЛЮБЫМ POST · ПРИ TIMEOUT СНАЧАЛА ПРОВЕРЬ MOODLE</text>',
    ]
    defs = (
        wash_defs()
        + '<marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">'
        '<path d="M 0,1 L 7,4 L 0,7 z" fill="var(--ink-soft)"/></marker>'
    )
    body.insert(1, f"<defs>{defs}</defs>")
    return doc(
        w,
        h,
        "Маршрут: view и snapshot читают, plan и check-plan локальные; start, fill и finish меняют Moodle по флагу",
        "\n  ".join(body),
    )


def pipeline_tall() -> str:
    w, h = 720, 830
    plates = [
        ("view", ("страница курса,", "раздела, теста"), "var(--brass)"),
        ("snapshot", ("вопросы открытой", "попытки (GET)"), "var(--brass)"),
        ("plan", ("черновик ответов", "с обоснованием"), "var(--teal)"),
        ("check-plan", ("формат, дырки,", "пауза 240–300 с"), "var(--teal)"),
        ("start / fill", ("попытка и ответы", "по флагу"), "var(--violet)"),
        ("finish", ("отправка один раз,", "проверка review"), "var(--crimson)"),
    ]
    body = [f'<rect width="{w}" height="{h}" fill="var(--bg)"/>', f"<defs>{wash_defs()}</defs>"]
    body.append(frame(w, h, 16))
    body.append(
        f'<text x="{w / 2}" y="58" text-anchor="middle" font-family="{MONO}" font-size="10" '
        f'letter-spacing="2.1" fill="var(--brass)">МАРШРУТ РАБОТЫ</text>'
    )
    x0, pw, ph = 70, 580, 82
    y_start, step = 86, 118
    for i, (code, caption, accent) in enumerate(plates):
        y = y_start + i * step
        body.append(pipeline_plate(x0, y, pw, ph, code, caption, accent, dashed=i >= 5))
        if i < len(plates) - 1:
            body.append(
                f'<path d="M {x0 + pw / 2},{y + ph + 4} L {x0 + pw / 2},{y + step - 8}" stroke="var(--ink-soft)" '
                f'stroke-width="1.1" stroke-dasharray="3 4" marker-end="url(#arrow)"/>'
            )
    by = y_start + 4 * step - 22
    body += [
        f'<path d="M {x0},{by} L {x0 + pw},{by}" stroke="var(--crimson)" stroke-width="1" stroke-dasharray="5 5" opacity="0.75"/>',
        f'<text x="{x0}" y="{by - 8}" font-family="{MONO}" font-size="9" letter-spacing="1.2" fill="var(--teal)">БЕЗ ЗАПИСИ</text>',
        f'<text x="{x0 + pw}" y="{by - 8}" text-anchor="end" font-family="{MONO}" font-size="9" letter-spacing="1.2" fill="var(--crimson)">POST · НУЖЕН ФЛАГ</text>',
        f'<text x="{w / 2}" y="{h - 22}" text-anchor="middle" font-family="{MONO}" font-size="9.2" letter-spacing="1.3" fill="var(--crimson)">start · fill · finish МЕНЯЮТ MOODLE · ПАУЗА 240–300 с</text>',
    ]
    defs = (
        wash_defs()
        + '<marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">'
        '<path d="M 0,1 L 7,4 L 0,7 z" fill="var(--ink-soft)"/></marker>'
    )
    body.insert(1, f"<defs>{defs}</defs>")
    return doc(
        w,
        h,
        "Маршрут: view и snapshot читают, plan и check-plan локальные; start, fill и finish меняют Moodle по флагу",
        "\n  ".join(body),
    )


ICONS = {
    "install": """
      <path d="M -22,-6 L -10,-6 L -10,6 L -22,6 Z" fill="none" stroke="var(--brass)" stroke-width="1.6"/>
      <path d="M 4,-6 L 26,-6 L 26,6 L 4,6" fill="none" stroke="var(--brass)" stroke-width="1.6"/>
      <path d="M -4,0 L 2,0" stroke="var(--brass)" stroke-width="1.6"/>
      <path d="M -18,20 L 22,20" stroke="var(--violet)" stroke-width="1.6" stroke-linecap="round" stroke-dasharray="4 4"/>""",
    "quiz": """
      <rect x="-24" y="-24" width="48" height="48" rx="6" fill="none" stroke="var(--brass)" stroke-width="1.6"/>
      <path d="M -16,-12 L -12,-8 L -4,-18" fill="none" stroke="var(--teal)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M -16,6 L -12,10 L -4,0" fill="none" stroke="var(--teal)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M 2,-12 L 16,-12 M 2,6 L 16,6" stroke="var(--ink-soft)" stroke-width="1.6" stroke-linecap="round"/>""",
    "security": """
      <rect x="-22" y="-8" width="44" height="34" rx="6" fill="none" stroke="var(--crimson)" stroke-width="1.6"/>
      <path d="M -12,-8 L -12,-20 A 12,12 0 0 1 12,-20 L 12,-8" fill="none" stroke="var(--crimson)" stroke-width="1.6"/>
      <circle cx="0" cy="6" r="3.4" fill="var(--crimson)"/>
      <path d="M 0,9 L 0,17" stroke="var(--crimson)" stroke-width="1.8" stroke-linecap="round"/>""",
    "docs": """
      <path d="M -24,-22 L -6,-22 L 6,-10 L 6,22 L -24,22 Z" fill="none" stroke="var(--brass)" stroke-width="1.6" stroke-linejoin="round"/>
      <path d="M -6,-22 L -6,-10 L 6,-10" fill="none" stroke="var(--brass)" stroke-width="1.6"/>
      <path d="M -17,-2 L -1,-2 M -17,6 L -1,6 M -17,14 L -9,14" stroke="var(--violet)" stroke-width="1.5" stroke-linecap="round"/>
      <path d="M 6,14 L 24,14 L 24,-10" fill="none" stroke="var(--line-strong)" stroke-width="1.4" stroke-linejoin="round"/>""",
}


def seal(icon: str, ring: str, caption: str, accent: str, uid: str) -> str:
    cx, cy, r = 84, 116, 62
    return doc(
        168,
        212,
        f"{ring}: {caption}",
        f"""
  <defs>{crystal_defs(uid)}</defs>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="var(--bg-card)" stroke="var(--line-strong)" stroke-width="1.1"/>
  <circle cx="{cx}" cy="{cy}" r="{r - 5}" fill="none" stroke="var(--line)" stroke-width="0.8"/>
  <circle cx="{cx}" cy="{cy}" r="{r + 5}" fill="none" stroke="var(--line-strong)" stroke-width="0.6" stroke-dasharray="1 4"/>
  {ticks(cx, cy, r - 5, r - 1, 48, 4)}
  <g transform="translate({cx}, {cy})">
    <g class="orbit-a"><circle r="{r - 12}" fill="none" stroke="var(--line)" stroke-width="0.6"/>
      <circle cy="{-(r - 12)}" r="2.4" fill="{accent}"/></g>
    {ICONS[icon]}
  </g>
  <text x="{cx}" y="20" text-anchor="middle" font-family="{MONO}" font-size="8.4" letter-spacing="2.5" fill="var(--brass)">{ring}</text>
  <text x="{cx}" y="200" text-anchor="middle" font-family="{SANS}" font-size="10.8" fill="var(--ink-soft)">{caption}</text>
""",
        MOTION_CSS,
    )


def signature() -> str:
    w, h = 960, 132
    return doc(
        w,
        h,
        "Колофон набора do4-agent",
        f"""
  <defs>{wash_defs()}</defs>
  <rect width="{w}" height="{h}" fill="var(--bg)" fill-opacity="0"/>
  <path d="M 24,66 L 300,66" stroke="var(--line-strong)" stroke-width="0.9"/>
  <path d="M 660,66 L 936,66" stroke="var(--line-strong)" stroke-width="0.9"/>
  <g stroke="var(--brass)" stroke-width="0.9" fill="none">
    <circle cx="24" cy="66" r="2.2"/><circle cx="936" cy="66" r="2.2"/>
    <path d="M 306,66 L 316,61 L 326,66 L 316,71 Z"/>
    <path d="M 634,66 L 644,61 L 654,66 L 644,71 Z"/>
  </g>
  <text x="{w / 2}" y="56" text-anchor="middle" font-family="{SERIF}" font-size="19" font-style="italic" fill="var(--ink-soft)">
    Читать курс, а не угадывать ответы.
  </text>
  <text x="{w / 2}" y="82" text-anchor="middle" font-family="{MONO}" font-size="9.4" letter-spacing="2.2" fill="var(--muted)">
    DO4-AGENT · ИНСТРУКЦИИ + ИНСТРУМЕНТЫ · ПО РАЗРЕШЕНИЮ
  </text>
  <text x="{w / 2}" y="106" text-anchor="middle" font-family="{MONO}" font-size="8.6" letter-spacing="1.4" fill="var(--brass)">
    MOODLE DO4.PSKGU.RU · PYTHON 3.10+
  </text>
""",
    )


def social() -> str:
    """Карточка 1280x640 для Settings → Social preview."""
    w, h = 1280, 640
    body = [
        f'<rect width="{w}" height="{h}" fill="var(--bg)"/>',
        f'<rect width="{w}" height="{h}" fill="url(#graticule)" opacity="0.7"/>',
    ]
    body.append(frame(w, h))
    body.append(dial(1006, 320, 196, "sp", labels=False))
    body += [
        f'<text x="76" y="196" font-family="{MONO}" font-size="12" letter-spacing="2.6" fill="var(--brass)">DO4 · MOODLE PSKGU · AGENT TOOLKIT</text>',
        f'<text x="74" y="292" font-family="{SERIF}" font-size="84" font-weight="700" letter-spacing="-1.8" fill="var(--ink)">do4-agent</text>',
        f'<text x="76" y="344" font-family="{SERIF}" font-size="25" font-style="italic" fill="var(--ink-soft)">инструкции и Python-инструменты</text>',
        f'<text x="76" y="376" font-family="{SERIF}" font-size="25" font-style="italic" fill="var(--ink-soft)">для курсов Moodle do4.pskgu.ru</text>',
        '<path d="M 76,404 L 300,404" stroke="var(--line-strong)" stroke-width="1.1"/>',
        f'<text x="76" y="436" font-family="{MONO}" font-size="10.6" letter-spacing="1.7" fill="var(--muted)">ЧТЕНИЕ · СНИМОК · ПЛАН · ПРОВЕРКА ФОРМАТА</text>',
        f'<text x="76" y="460" font-family="{MONO}" font-size="10.6" letter-spacing="1.7" fill="var(--brass)">START · FILL · FINISH — ТОЛЬКО ПО РАЗРЕШЕНИЮ</text>',
        f'<text x="76" y="574" font-family="{MONO}" font-size="9.8" letter-spacing="1.3" fill="var(--muted)">PYTHON 3.10+ · COOKIE ВНЕ РЕПОЗИТОРИЯ · 30 ТЕСТОВ НА МАКЕТЕ</text>',
    ]
    body.insert(0, f"<defs>{wash_defs()}{crystal_defs('sp')}</defs>")
    return doc(
        w,
        h,
        "do4-agent — инструкции и Python-инструменты для курсов Moodle do4.pskgu.ru",
        "\n  ".join(body),
        MOTION_CSS,
    )


def badge(label: str, value: str, accent: str, uid: str) -> str:
    def advance(text: str) -> float:
        # Приблизительная ширина DejaVu Sans Mono: латиница уже кириллицы.
        return sum(7.4 if ord(ch) < 128 else 7.9 for ch in text)

    label_w = 28 + advance(label)
    value_w = 28 + advance(value)
    w = label_w + value_w
    return doc(
        int(round(w)),
        30,
        f"{label}: {value}",
        f"""
  <defs>
    <linearGradient id="sheen-{uid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="var(--bg-card)"/>
      <stop offset="100%" stop-color="var(--bg-2)"/>
    </linearGradient>
    <clipPath id="pill-{uid}"><rect width="{w:.0f}" height="30" rx="15"/></clipPath>
  </defs>
  <g clip-path="url(#pill-{uid})">
    <rect width="{w:.0f}" height="30" fill="url(#sheen-{uid})"/>
    <rect x="{label_w:.1f}" width="{value_w:.1f}" height="30" fill="{accent}" opacity="0.14"/>
    <path d="M {label_w:.1f},4 L {label_w:.1f},26" stroke="{accent}" stroke-width="1" stroke-opacity="0.5"/>
  </g>
  <rect x="0.6" y="0.6" width="{w - 1.2:.1f}" height="28.8" rx="14.4" fill="none" stroke="var(--line-strong)" stroke-width="1.2"/>
  <text x="18" y="20" font-family="{MONO}" font-size="11" fill="var(--muted)">{label}</text>
  <text x="{label_w + 18:.1f}" y="20" font-family="{MONO}" font-size="11" font-weight="700" fill="{accent}">{value}</text>
""",
    )


def _render_social_png() -> None:
    """Опционально: social-preview.png через node + @resvg/resvg-js."""
    import shutil
    import subprocess

    script = ROOT / "tools" / "render-png.mjs"
    if not shutil.which("node") or not script.exists():
        return
    env = dict(os.environ)
    local_modules = ROOT / "node_modules"
    if local_modules.is_dir():
        env["NODE_PATH"] = os.pathsep.join(filter(None, [str(local_modules), env.get("NODE_PATH")]))
    try:
        subprocess.run(
            ["node", str(script), "--social-only"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            env=env,
        )
        print("  ✓ .github/assets/social-preview.png")
    except (OSError, subprocess.CalledProcessError):
        print("  · PNG не пересобран (нужен npm i --no-save @resvg/resvg-js)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "banner.svg": banner(1280, 440, compact=False, motion=True, uid="b"),
        "banner-still.svg": banner(1280, 440, compact=False, motion=False, uid="bs"),
        "banner-compact.svg": banner(760, 620, compact=True, motion=True, uid="c"),
        "banner-compact-still.svg": banner(760, 620, compact=True, motion=False, uid="cs"),
        "pipeline.svg": pipeline_wide(),
        "pipeline-compact.svg": pipeline_tall(),
        "seal-agent.svg": seal("docs", "ПРАВИЛА АГЕНТА", "AGENTS.md", "var(--violet)", "sa"),
        "seal-quiz.svg": seal("quiz", "НАВЫК", "SKILL.md", "var(--teal)", "sq"),
        "seal-security.svg": seal(
            "security", "БЕЗОПАСНОСТЬ", "docs/security.md", "var(--crimson)", "ss"
        ),
        "seal-docs.svg": seal("install", "ПРАКТИКА", "docs/quiz-guide.md", "var(--brass)", "sd"),
        "signature.svg": signature(),
        "badge-python.svg": badge("python", "3.10+", "var(--brass)", "bp"),
        "badge-tests.svg": badge("tests", "30 ok", "var(--teal)", "bt"),
        "badge-flags.svg": badge("действия", "по флагу", "var(--violet)", "bf"),
        "badge-pause.svg": badge("пауза", "240–300 с", "var(--crimson)", "bq"),
        "badge-license.svg": badge("лицензия", "MIT", "var(--violet)", "bl"),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print(f"  ✓ .github/assets/{name}")

    # Тёмные двойники печатей: их GitHub подставляет через <picture>, когда
    # media-запросы внутри SVG вырезаны санитайзером.
    global DARK_ONLY
    DARK_ONLY = True
    try:
        for name in ("seal-agent", "seal-quiz", "seal-security", "seal-docs"):
            icon, ring, caption, accent, uid = {
                "seal-agent": ("docs", "ПРАВИЛА АГЕНТА", "AGENTS.md", "var(--violet)", "sad"),
                "seal-quiz": ("quiz", "НАВЫК", "SKILL.md", "var(--teal)", "sqd"),
                "seal-security": (
                    "security",
                    "БЕЗОПАСНОСТЬ",
                    "docs/security.md",
                    "var(--crimson)",
                    "ssd",
                ),
                "seal-docs": ("install", "ПРАКТИКА", "docs/quiz-guide.md", "var(--brass)", "sdd"),
            }[name]
            dark_doc = seal(icon, ring, caption, accent, uid)
            (OUT / f"{name}-dark.svg").write_text(dark_doc, encoding="utf-8")
            print(f"  ✓ .github/assets/{name}-dark.svg")
    finally:
        DARK_ONLY = False

    (OUT / "social-preview.svg").write_text(social(), encoding="utf-8")
    print("  ✓ .github/assets/social-preview.svg")

    _render_social_png()


if __name__ == "__main__":
    main()
