"""Profit-sharing (bagi hasil) schedule and payment-status rules.

The rules, exactly:

* Day 0 is the date the investor's funds are received.
* Profit share is due every 30 days: day 30, 60, 90, ... 360.
* Each due date has a 7-day grace period: deadline = day 37, 67, 97, ... 367.
* Amount per period = porsi_bagi_hasil x principal (3% -> Rp30 juta per Rp1 miliar).
* The last period (period 12) also returns the full principal.
* Status of a payment:
    - "Tepat waktu"   paid on or before the due date (day <= 30 of the period)
    - "Masa tenggang" paid on days 31-37 of the period
    - "Terlambat"     paid after the deadline (day 38 of the period or later)
* Profit share is calculated and paid per 30-day period only, never per
  delivery batch or truck cycle.

Days are counted in calendar days from day 0, not in calendar months.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

HARI_PER_PERIODE = 30
MASA_TENGGANG_HARI = 7

# Statuses for a paid period.
TEPAT_WAKTU = "Tepat waktu"
MASA_TENGGANG = "Masa tenggang"
TERLAMBAT = "Terlambat"
# Statuses for a period with no payment recorded as of the report date.
DIJADWALKAN = "Dijadwalkan"
BELUM_DIBAYAR_TENGGANG = "Belum dibayar (masa tenggang)"
BELUM_DIBAYAR_TERLAMBAT = "Belum dibayar (terlambat)"

STATUS_LUNAS = (TEPAT_WAKTU, MASA_TENGGANG, TERLAMBAT)


@dataclass(frozen=True)
class JadwalPeriode:
    """One 30-day period of the investment and its profit-share obligation."""

    periode: int
    tanggal_dana_diterima: date
    bagi_hasil: int
    pengembalian_pokok: int

    @property
    def hari_mulai(self) -> int:
        return HARI_PER_PERIODE * (self.periode - 1)

    @property
    def hari_akhir(self) -> int:
        """Last day (inclusive) of the 30-day operating window."""
        return HARI_PER_PERIODE * self.periode - 1

    @property
    def hari_jatuh_tempo(self) -> int:
        return HARI_PER_PERIODE * self.periode

    @property
    def hari_tenggat(self) -> int:
        return self.hari_jatuh_tempo + MASA_TENGGANG_HARI

    @property
    def tanggal_mulai(self) -> date:
        return self.tanggal_dana_diterima + timedelta(days=self.hari_mulai)

    @property
    def tanggal_akhir(self) -> date:
        return self.tanggal_dana_diterima + timedelta(days=self.hari_akhir)

    @property
    def jatuh_tempo(self) -> date:
        return self.tanggal_dana_diterima + timedelta(days=self.hari_jatuh_tempo)

    @property
    def tenggat(self) -> date:
        return self.tanggal_dana_diterima + timedelta(days=self.hari_tenggat)

    @property
    def total(self) -> int:
        """Total due this period: profit share plus (period 12 only) the principal."""
        return self.bagi_hasil + self.pengembalian_pokok

    def hari_ke(self, d: date) -> int:
        """Day number of `d` counted from day 0 (fund receipt)."""
        return (d - self.tanggal_dana_diterima).days


def parse_porsi(nilai) -> Decimal:
    """Accept 0.03 or '3%' and return Decimal('0.03'). A bare 3 is rejected as ambiguous."""
    if isinstance(nilai, str):
        teks = nilai.strip().replace(",", ".")
        if teks.endswith("%"):
            porsi = Decimal(teks[:-1].strip()) / 100
        else:
            porsi = Decimal(teks)
    else:
        porsi = Decimal(str(nilai))
    if not (0 < porsi < 1):
        raise ValueError(
            f"porsi_bagi_hasil {nilai!r} tidak valid: tulis 0.03 atau \"3%\" (3% dari pokok per 30 hari)."
        )
    return porsi


def jumlah_bagi_hasil(pokok: int, porsi) -> int:
    """Profit share per 30-day period in whole rupiah: porsi x principal."""
    hasil = parse_porsi(porsi) * Decimal(int(pokok))
    return int(hasil.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def buat_jadwal(
    tanggal_dana_diterima: date, pokok: int, porsi="0.03", jumlah_periode: int = 12
) -> list[JadwalPeriode]:
    """Build the full schedule: one entry per 30-day period, principal returned in the last."""
    if jumlah_periode < 1:
        raise ValueError("jumlah_periode minimal 1.")
    if pokok <= 0:
        raise ValueError("pokok_investasi harus lebih dari 0.")
    bagi_hasil = jumlah_bagi_hasil(pokok, porsi)
    return [
        JadwalPeriode(
            periode=k,
            tanggal_dana_diterima=tanggal_dana_diterima,
            bagi_hasil=bagi_hasil,
            pengembalian_pokok=int(pokok) if k == jumlah_periode else 0,
        )
        for k in range(1, jumlah_periode + 1)
    ]


def ambil_periode(jadwal: list[JadwalPeriode], periode: int) -> JadwalPeriode:
    if not 1 <= periode <= len(jadwal):
        raise ValueError(f"Periode {periode} di luar jadwal (1–{len(jadwal)}).")
    return jadwal[periode - 1]


def klasifikasi_status(
    jadwal: JadwalPeriode, tanggal_bayar: date | None, per_tanggal: date
) -> str:
    """Classify one period's payment as of `per_tanggal` (the report date).

    A payment dated after `per_tanggal` has not happened yet from the report's
    point of view, so it is treated as unpaid.
    """
    if tanggal_bayar is not None and tanggal_bayar <= per_tanggal:
        if tanggal_bayar <= jadwal.jatuh_tempo:
            return TEPAT_WAKTU
        if tanggal_bayar <= jadwal.tenggat:
            return MASA_TENGGANG
        return TERLAMBAT
    if per_tanggal <= jadwal.jatuh_tempo:
        return DIJADWALKAN
    if per_tanggal <= jadwal.tenggat:
        return BELUM_DIBAYAR_TENGGANG
    return BELUM_DIBAYAR_TERLAMBAT


def kelas_status(status: str) -> str:
    """CSS class for a status badge."""
    return {
        TEPAT_WAKTU: "ok",
        MASA_TENGGANG: "tenggang",
        TERLAMBAT: "telat",
        DIJADWALKAN: "jadwal",
        BELUM_DIBAYAR_TENGGANG: "tenggang",
        BELUM_DIBAYAR_TERLAMBAT: "telat",
    }[status]


def ikon_status(status: str) -> str:
    """Text icon so a status never relies on colour alone."""
    return {
        TEPAT_WAKTU: "✓",
        MASA_TENGGANG: "◔",
        TERLAMBAT: "!",
        DIJADWALKAN: "○",
        BELUM_DIBAYAR_TENGGANG: "◔",
        BELUM_DIBAYAR_TERLAMBAT: "!",
    }[status]
