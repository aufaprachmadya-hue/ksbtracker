"""Load the investor configuration (config/investor.yaml)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml

from .data import DataError, parse_tanggal
from .jadwal import JadwalPeriode, buat_jadwal, parse_porsi

WAJIB = ("nama_investor", "pokok_investasi", "tanggal_dana_diterima", "porsi_bagi_hasil", "jumlah_periode")


@dataclass(frozen=True)
class Pembayaran:
    """A profit-share payment to the investor for one 30-day period."""

    periode: int
    tanggal_bayar: date
    referensi: str = ""


@dataclass
class Investor:
    nama_investor: str
    pokok_investasi: int
    tanggal_dana_diterima: date
    porsi_bagi_hasil: Decimal
    jumlah_periode: int
    modal_kerja_total: int
    sapaan: str = "Bapak/Ibu"
    mode_contoh: bool = True
    pembayaran: dict[int, Pembayaran] = field(default_factory=dict)

    @property
    def porsi_dampak(self) -> float:
        """Investor's share of total working capital, used to attribute impact."""
        return min(1.0, self.pokok_investasi / self.modal_kerja_total)

    def jadwal(self) -> list[JadwalPeriode]:
        return buat_jadwal(
            self.tanggal_dana_diterima, self.pokok_investasi, self.porsi_bagi_hasil, self.jumlah_periode
        )

    def tanggal_bayar(self, periode: int) -> date | None:
        p = self.pembayaran.get(periode)
        return p.tanggal_bayar if p else None


def _bilangan_bulat(nilai, nama: str) -> int:
    if isinstance(nilai, bool):
        raise DataError([f"{nama}: harus berupa angka bulat, bukan {nilai!r}."])
    if isinstance(nilai, int):
        return nilai
    if isinstance(nilai, float) and nilai.is_integer():
        return int(nilai)
    if isinstance(nilai, str) and nilai.strip().replace("_", "").isdigit():
        return int(nilai.strip().replace("_", ""))
    raise DataError([f"{nama}: harus berupa angka bulat tanpa titik/koma (contoh 1000000000), bukan {nilai!r}."])


def muat_investor(path: str | Path) -> Investor:
    path = Path(path)
    if not path.exists():
        raise DataError([f"File konfigurasi tidak ditemukan: {path}"])
    with path.open(encoding="utf-8") as f:
        isi = yaml.safe_load(f) or {}

    kurang = [k for k in WAJIB if isi.get(k) in (None, "")]
    if kurang:
        raise DataError([f"{path}: kolom wajib belum diisi: {', '.join(kurang)}"])

    pokok = _bilangan_bulat(isi["pokok_investasi"], "pokok_investasi")
    jumlah_periode = _bilangan_bulat(isi["jumlah_periode"], "jumlah_periode")
    modal_kerja = _bilangan_bulat(isi.get("modal_kerja_total") or pokok, "modal_kerja_total")
    if pokok <= 0 or modal_kerja <= 0 or jumlah_periode < 1:
        raise DataError([f"{path}: pokok_investasi, modal_kerja_total dan jumlah_periode harus lebih dari 0."])
    if modal_kerja < pokok:
        raise DataError([f"{path}: modal_kerja_total tidak boleh lebih kecil dari pokok_investasi."])
    try:
        porsi = parse_porsi(isi["porsi_bagi_hasil"])
        tanggal_dana = parse_tanggal(isi["tanggal_dana_diterima"])
    except ValueError as e:
        raise DataError([f"{path}: {e}"]) from e

    pembayaran: dict[int, Pembayaran] = {}
    galat: list[str] = []
    for i, baris in enumerate(isi.get("pembayaran_bagi_hasil") or [], start=1):
        try:
            periode = _bilangan_bulat(baris.get("periode"), "periode")
            tgl = parse_tanggal(baris.get("tanggal_bayar"))
        except (ValueError, DataError, AttributeError) as e:
            galat.append(f"pembayaran_bagi_hasil #{i}: {e}")
            continue
        if not 1 <= periode <= jumlah_periode:
            galat.append(f"pembayaran_bagi_hasil #{i}: periode {periode} di luar 1–{jumlah_periode}.")
        elif periode in pembayaran:
            galat.append(f"pembayaran_bagi_hasil #{i}: periode {periode} tercatat lebih dari sekali.")
        elif tgl < tanggal_dana:
            galat.append(f"pembayaran_bagi_hasil #{i}: tanggal bayar sebelum tanggal dana diterima.")
        else:
            pembayaran[periode] = Pembayaran(periode, tgl, str(baris.get("referensi") or ""))
    if galat:
        raise DataError([f"{path}: {g}" for g in galat])

    return Investor(
        nama_investor=str(isi["nama_investor"]),
        pokok_investasi=pokok,
        tanggal_dana_diterima=tanggal_dana,
        porsi_bagi_hasil=porsi,
        jumlah_periode=jumlah_periode,
        modal_kerja_total=modal_kerja,
        sapaan=str(isi.get("sapaan") or "Bapak/Ibu"),
        mode_contoh=bool(isi.get("mode_contoh", True)),
        pembayaran=pembayaran,
    )
