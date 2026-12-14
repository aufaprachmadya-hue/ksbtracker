"""Minimal inline-SVG column charts (no JavaScript needed to draw; works in the PDF too).

Follows a quiet chart style: thin columns (<= 24px) with 4px rounded tops and a
square baseline, hairline solid gridlines, a dashed reference line that carries
its own name and value, selective value labels, and text in text colours only.
Each column is a focusable group with a `data-tip`, which the dashboard's small
script turns into a hover/focus tooltip.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from markupsafe import Markup, escape

WARNA_SERI = "#4E7A53"
WARNA_SOROT = "#8A3B32"
TEKS_UTAMA = "#1F2A20"
TEKS_SEKUNDER = "#5F6B60"
GARIS_GRID = "#E2E7E1"
GARIS_DASAR = "#B9C3B8"
FONT = "Inter, 'Segoe UI', Roboto, Arial, 'Liberation Sans', sans-serif"


@dataclass(frozen=True)
class Titik:
    label: str
    nilai: float | None
    sorot: bool = False
    tip: str = ""


def langkah_rapi(maks: float, jumlah: int = 4) -> float:
    """A clean tick step (1, 2, 2.5 or 5 x 10^n) giving about `jumlah` intervals."""
    if maks <= 0:
        return 1.0
    kasar = maks / jumlah
    besar = 10 ** math.floor(math.log10(kasar))
    for f in (1, 2, 2.5, 5, 10):
        if kasar <= f * besar + 1e-9:
            return f * besar
    return 10 * besar


def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def grafik_kolom(
    titik: list[Titik],
    *,
    format_sumbu: Callable[[float], str],
    format_label: Callable[[float], str],
    deskripsi: str,
    acuan: tuple[float, str] | None = None,
    label: str = "sorot",
    lebar: int = 640,
    tinggi: int = 220,
) -> Markup:
    """Render a single-series column chart.

    label: which columns get a value on their cap: "sorot" (highlighted ones),
    "terakhir" (the last non-empty one) or "semua".
    """
    kiri, kanan, atas, bawah = 62, 12, 26, 26
    lebar_plot = lebar - kiri - kanan
    tinggi_plot = tinggi - atas - bawah
    nilai = [t.nilai for t in titik if t.nilai is not None]
    puncak = max(nilai + ([acuan[0]] if acuan else []) + [0])
    langkah = langkah_rapi(puncak or 1)
    ymaks = max(langkah, math.ceil(puncak / langkah) * langkah)
    if puncak / ymaks > 0.9:
        ymaks += langkah  # headroom for the cap label

    def y(v: float) -> float:
        return atas + tinggi_plot * (1 - v / ymaks)

    dasar = y(0)
    pita = lebar_plot / max(1, len(titik))
    lebar_kolom = min(24.0, pita * 0.56)

    bagian: list[str] = []
    # Gridlines and y-axis ticks.
    v = 0.0
    while v <= ymaks + 1e-9:
        yy = y(v)
        if v > 0:
            bagian.append(
                f'<line x1="{kiri}" x2="{kiri + lebar_plot}" y1="{_f(yy)}" y2="{_f(yy)}" '
                f'stroke="{GARIS_GRID}" stroke-width="1"/>'
            )
        bagian.append(
            f'<text x="{kiri - 8}" y="{_f(yy + 3.5)}" text-anchor="end" font-size="10.5" '
            f'fill="{TEKS_SEKUNDER}">{escape(format_sumbu(v))}</text>'
        )
        v += langkah

    # Which columns carry a value label.
    terakhir = max((i for i, t in enumerate(titik) if t.nilai is not None), default=-1)
    diberi_label = {
        i
        for i, t in enumerate(titik)
        if t.nilai is not None
        and (label == "semua" or (label == "sorot" and t.sorot) or (label == "terakhir" and i == terakhir))
    }

    # Columns.
    for i, t in enumerate(titik):
        cx = kiri + pita * (i + 0.5)
        bagian.append(
            f'<text x="{_f(cx)}" y="{_f(dasar + 16)}" text-anchor="middle" font-size="10.5" '
            f'fill="{TEKS_SEKUNDER}">{escape(t.label)}</text>'
        )
        if t.nilai is None:
            continue
        tip = t.tip or f"{t.label}: {format_label(t.nilai)}"
        x0, x1 = cx - lebar_kolom / 2, cx + lebar_kolom / 2
        yt = y(max(t.nilai, 0))
        h = dasar - yt
        r = min(4.0, h, lebar_kolom / 2)
        warna = WARNA_SOROT if t.sorot else WARNA_SERI
        jalur = (
            f"M{_f(x0)},{_f(dasar)} L{_f(x0)},{_f(yt + r)} Q{_f(x0)},{_f(yt)} {_f(x0 + r)},{_f(yt)} "
            f"L{_f(x1 - r)},{_f(yt)} Q{_f(x1)},{_f(yt)} {_f(x1)},{_f(yt + r)} L{_f(x1)},{_f(dasar)} Z"
        )
        bagian.append(
            f'<g class="kolom" tabindex="0" role="img" aria-label="{escape(tip)}" data-tip="{escape(tip)}">'
            f'<rect class="hit" x="{_f(cx - pita / 2 + 1)}" y="{atas}" width="{_f(pita - 2)}" '
            f'height="{_f(tinggi_plot)}" fill="transparent"/>'
            f'<path class="tanda" d="{jalur}" fill="{warna}"/></g>'
        )
        if i in diberi_label:
            bagian.append(
                f'<text x="{_f(cx)}" y="{_f(yt - 6)}" text-anchor="middle" font-size="11" font-weight="600" '
                f'fill="{TEKS_UTAMA}">{escape(format_label(t.nilai))}</text>'
            )

    # Baseline.
    bagian.append(
        f'<line x1="{kiri}" x2="{kiri + lebar_plot}" y1="{_f(dasar)}" y2="{_f(dasar)}" '
        f'stroke="{GARIS_DASAR}" stroke-width="1"/>'
    )

    # Reference line (drawn over the columns) with its name and value.
    if acuan:
        ya = y(acuan[0])
        bagian.append(
            f'<line x1="{kiri}" x2="{kiri + lebar_plot}" y1="{_f(ya)}" y2="{_f(ya)}" stroke="{TEKS_SEKUNDER}" '
            f'stroke-width="1.5" stroke-dasharray="6 4"/>'
        )
        bagian.append(
            f'<text x="{kiri + lebar_plot}" y="{_f(ya - 6)}" text-anchor="end" font-size="10" '
            f'fill="{TEKS_SEKUNDER}">{escape(acuan[1])} · {escape(format_label(acuan[0]))}</text>'
        )

    return Markup(
        f'<svg class="grafik" viewBox="0 0 {lebar} {tinggi}" width="100%" '
        f'preserveAspectRatio="xMidYMid meet" role="group" aria-label="{escape(deskripsi)}" '
        f'font-family="{escape(FONT)}" xmlns="http://www.w3.org/2000/svg">' + "".join(bagian) + "</svg>"
    )
