"""Read and validate the per-period delivery CSV (data/periode_XX.csv)."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import yaml

KOLOM = [
    "batch_id",
    "tanggal_loading",
    "pabrik_asal",
    "berat_loading_kg",
    "berat_timbang_customer_kg",
    "harga_jual_per_kg",
    "harga_beli_per_kg",
    "biaya_logistik",
    "no_invoice",
    "tanggal_bayar_maincon",
    "status_dokumen",
]

STANDAR_SUSUT = 0.01  # shrinkage standard: <= 1%


class DataError(Exception):
    """Input data problem; carries every message so the user can fix them in one go."""

    def __init__(self, pesan: list[str]):
        self.pesan = pesan
        super().__init__("\n".join(pesan))


@dataclass(frozen=True)
class Batch:
    batch_id: str
    tanggal_loading: date
    pabrik_asal: str
    berat_loading_kg: float
    berat_timbang_customer_kg: float
    harga_jual_per_kg: float
    harga_beli_per_kg: float
    biaya_logistik: float
    no_invoice: str
    tanggal_bayar_maincon: date | None
    dokumen_lengkap: bool

    @property
    def susut_kg(self) -> float:
        return self.berat_loading_kg - self.berat_timbang_customer_kg

    @property
    def susut(self) -> float:
        """Shrinkage ratio = (loading - customer weight) / loading."""
        return self.susut_kg / self.berat_loading_kg

    @property
    def pendapatan(self) -> float:
        """Revenue is invoiced on the customer's (settlement) weight."""
        return self.berat_timbang_customer_kg * self.harga_jual_per_kg

    @property
    def biaya_cangkang(self) -> float:
        """Shell is bought from the mill on the loading weight."""
        return self.berat_loading_kg * self.harga_beli_per_kg

    def lunas_per(self, per_tanggal: date) -> bool:
        """Has the main contractor paid this batch's invoice by `per_tanggal`?"""
        return self.tanggal_bayar_maincon is not None and self.tanggal_bayar_maincon <= per_tanggal


def parse_tanggal(nilai) -> date:
    """Accept a date object, 'YYYY-MM-DD' or 'DD/MM/YYYY'."""
    if isinstance(nilai, datetime):
        return nilai.date()
    if isinstance(nilai, date):
        return nilai
    teks = str(nilai or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(teks, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"tanggal {teks!r} tidak dikenali; gunakan format YYYY-MM-DD (contoh 2027-03-05)")


_ANGKA = re.compile(r"^\d+(\.\d+)?$")
_MIRIP_RIBUAN = re.compile(r"^\d{1,3}(\.\d{3})+$")


def parse_angka(nilai: str) -> float:
    """Plain number with an optional '.' decimal. Thousands separators are rejected on purpose:
    '25.120' (three digits after the dot) is refused as ambiguous instead of being read as 25,12 kg."""
    teks = (nilai or "").strip()
    if _MIRIP_RIBUAN.match(teks):
        raise ValueError(f"angka {teks!r} ambigu (pemisah ribuan?); tulis tanpa titik, contoh 25120")
    if not _ANGKA.match(teks):
        raise ValueError(
            f"angka {teks!r} tidak valid; tulis tanpa pemisah ribuan dan pakai titik untuk desimal (contoh 25120 atau 1200.5)"
        )
    return float(teks)


def path_periode(data_dir: str | Path, periode: int) -> Path:
    return Path(data_dir) / f"periode_{periode:02d}.csv"


def periode_tersedia(data_dir: str | Path) -> list[int]:
    """Periods that have a data/periode_XX.csv file, sorted."""
    hasil = []
    for p in Path(data_dir).glob("periode_*.csv"):
        m = re.fullmatch(r"periode_(\d{2})\.csv", p.name)
        if m:
            hasil.append(int(m.group(1)))
    return sorted(hasil)


def muat_batch(path: str | Path) -> list[Batch]:
    """Load one period's CSV. Raises DataError listing every problem found."""
    path = Path(path)
    if not path.exists():
        raise DataError([f"File data tidak ditemukan: {path}"])
    with path.open(encoding="utf-8-sig", newline="") as f:
        teks = f.read()
    baris_pertama = teks.splitlines()[0] if teks else ""
    if ";" in baris_pertama and "," not in baris_pertama:
        raise DataError([f"{path}: pemisah kolom harus koma (,), bukan titik koma (;). Simpan ulang sebagai CSV UTF-8 (comma delimited)."])

    pembaca = csv.DictReader(teks.splitlines())
    header = [h.strip() for h in (pembaca.fieldnames or [])]
    kurang = [k for k in KOLOM if k not in header]
    if kurang:
        raise DataError([f"{path}: kolom wajib tidak ada: {', '.join(kurang)}"])

    batches: list[Batch] = []
    galat: list[str] = []
    terlihat: set[str] = set()
    for nomor, mentah in enumerate(pembaca, start=2):  # row 1 is the header
        r = {(k or "").strip(): (v or "").strip() for k, v in mentah.items()}
        if not any(r.values()):
            continue  # skip blank lines
        lokasi = f"{path.name} baris {nomor}"
        try:
            batch_id = r["batch_id"]
            if not batch_id:
                raise ValueError("batch_id kosong")
            if batch_id in terlihat:
                raise ValueError(f"batch_id {batch_id} ganda")
            status = r["status_dokumen"].lower()
            if status not in ("ya", "tidak"):
                raise ValueError(f"status_dokumen harus 'ya' atau 'tidak', bukan {r['status_dokumen']!r}")
            b = Batch(
                batch_id=batch_id,
                tanggal_loading=parse_tanggal(r["tanggal_loading"]),
                pabrik_asal=r["pabrik_asal"] or "(tidak diisi)",
                berat_loading_kg=parse_angka(r["berat_loading_kg"]),
                berat_timbang_customer_kg=parse_angka(r["berat_timbang_customer_kg"]),
                harga_jual_per_kg=parse_angka(r["harga_jual_per_kg"]),
                harga_beli_per_kg=parse_angka(r["harga_beli_per_kg"]),
                biaya_logistik=parse_angka(r["biaya_logistik"]),
                no_invoice=r["no_invoice"],
                tanggal_bayar_maincon=parse_tanggal(r["tanggal_bayar_maincon"]) if r["tanggal_bayar_maincon"] else None,
                dokumen_lengkap=status == "ya",
            )
            if b.berat_loading_kg <= 0:
                raise ValueError("berat_loading_kg harus lebih dari 0")
            if b.tanggal_bayar_maincon and b.tanggal_bayar_maincon < b.tanggal_loading:
                raise ValueError("tanggal_bayar_maincon lebih awal dari tanggal_loading")
            if b.tanggal_bayar_maincon and not b.no_invoice:
                raise ValueError("tanggal_bayar_maincon terisi tetapi no_invoice kosong")
        except ValueError as e:
            galat.append(f"{lokasi}: {e}")
            continue
        terlihat.add(batch_id)
        batches.append(b)

    if galat:
        raise DataError(galat)
    if not batches:
        raise DataError([f"{path}: tidak ada baris data."])
    return batches


def periksa_batch(batches: list[Batch], tanggal_mulai: date, tanggal_akhir: date) -> list[str]:
    """Soft checks that do not stop the report; returned as warnings."""
    peringatan = []
    for b in batches:
        if not tanggal_mulai <= b.tanggal_loading <= tanggal_akhir:
            peringatan.append(
                f"{b.batch_id}: tanggal_loading {b.tanggal_loading.isoformat()} di luar periode "
                f"({tanggal_mulai.isoformat()} s.d. {tanggal_akhir.isoformat()})."
            )
        if b.berat_timbang_customer_kg > b.berat_loading_kg:
            peringatan.append(f"{b.batch_id}: berat timbang pelanggan lebih besar dari berat loading.")
        if b.berat_loading_kg < 1000:
            peringatan.append(f"{b.batch_id}: berat loading {b.berat_loading_kg:g} kg — apakah tertulis dalam ton? Isi dalam kg.")
        if b.susut > 0.05:
            peringatan.append(f"{b.batch_id}: susut {b.susut:.1%} — periksa kemungkinan salah ketik.")
    return peringatan


def muat_catatan(data_dir: str | Path, periode: int) -> dict[str, list[str]]:
    """Optional management notes: data/catatan_periode_XX.yaml with `catatan` and `rencana` lists."""
    path = Path(data_dir) / f"catatan_periode_{periode:02d}.yaml"
    if not path.exists():
        return {"catatan": [], "rencana": []}
    with path.open(encoding="utf-8") as f:
        isi = yaml.safe_load(f) or {}
    return {
        "catatan": [str(x) for x in isi.get("catatan") or []],
        "rencana": [str(x) for x in isi.get("rencana") or []],
    }
