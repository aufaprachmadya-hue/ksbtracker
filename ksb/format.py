"""Indonesian number and date formatting (thousands '.', decimal ',')."""

from __future__ import annotations

from datetime import date

BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
BULAN_PENDEK = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def angka(x: float, desimal: int = 0) -> str:
    """2630.45 -> '2.630' (desimal=0) or '2.630,5' (desimal=1)."""
    if x is None:
        return "–"
    teks = f"{abs(x):,.{desimal}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    # Avoid printing "-0" / "-0,0" for values that round to zero.
    nol = float(teks.replace(".", "").replace(",", ".")) == 0
    return ("−" if x < 0 and not nol else "") + teks


def rupiah(x: float) -> str:
    """Full rupiah amount: 30000000 -> 'Rp30.000.000'."""
    if x is None:
        return "–"
    nilai = round(x)
    return ("−" if nilai < 0 else "") + "Rp" + angka(abs(nilai), 0)


def rupiah_ringkas(x: float, desimal: int = 1) -> str:
    """Short rupiah amount: 1_170_000_000 -> 'Rp1,17 miliar', 262_400_000 -> 'Rp262,4 juta',
    30_000_000 -> 'Rp30 juta'."""
    if x is None:
        return "–"
    tanda = "−" if x < 0 else ""
    a = abs(x)
    if a >= 1e9:
        teks = angka(a / 1e9, 2)
        if "," in teks:
            teks = teks.rstrip("0").rstrip(",")
        return f"{tanda}Rp{teks} miliar"
    if a >= 1e6:
        teks = angka(a / 1e6, desimal)
        if "," in teks:
            teks = teks.rstrip("0").rstrip(",")
        return f"{tanda}Rp{teks} juta"
    return tanda + rupiah(a)


def persen(x: float, desimal: int = 1) -> str:
    """Ratio to percent: 0.0088 -> '0,9%' (desimal=1)."""
    if x is None:
        return "–"
    return angka(x * 100, desimal) + "%"


def kali(x: float, desimal: int = 1) -> str:
    """Coverage multiple: 8.73 -> '8,7×'."""
    if x is None:
        return "–"
    return angka(x, desimal) + "×"


def tanggal(d: date | None) -> str:
    """date(2027, 1, 4) -> '4 Januari 2027'."""
    if d is None:
        return "–"
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def tanggal_pendek(d: date | None, tahun: bool = True) -> str:
    """date(2027, 1, 4) -> '4 Jan 2027' (or '4 Jan' without the year)."""
    if d is None:
        return "–"
    teks = f"{d.day} {BULAN_PENDEK[d.month - 1]}"
    return f"{teks} {d.year}" if tahun else teks


def rentang_tanggal(mulai: date, akhir: date) -> str:
    """'5 Maret – 3 April 2027', or '4 – 30 Januari 2027' within one month."""
    if mulai.year != akhir.year:
        return f"{tanggal(mulai)} – {tanggal(akhir)}"
    if mulai.month != akhir.month:
        return f"{mulai.day} {BULAN[mulai.month - 1]} – {tanggal(akhir)}"
    return f"{mulai.day} – {tanggal(akhir)}"
