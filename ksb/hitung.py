"""Per-period calculations: operations, finance and (estimated) environmental impact."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import date

from .data import STANDAR_SUSUT, Batch

# --- Impact assumptions (all results are estimates) -------------------------------
NILAI_KALOR_CANGKANG = 4000      # kcal/kg, palm kernel shell (approx.)
NILAI_KALOR_BATUBARA = 4200      # kcal/kg, coal ICI-4
FAKTOR_CO2_BATUBARA = 1.69       # t CO2 per t coal = 4,2 Gcal x 4,1868 GJ/Gcal x 96,1 kg CO2/GJ (IPCC 2006)
JARAK_ANGKUT_KM = 750            # km, South Sumatra mill -> West Java boiler
FAKTOR_EMISI_ANGKUTAN = 0.08     # kg CO2 per ton-km (truck)
KADAR_SULFUR_BATUBARA = 0.004    # 0,4% S
KADAR_SULFUR_CANGKANG = 0.001    # 0,1% S
FAKTOR_S_KE_SO2 = 2              # 64 g SO2 per 32 g S
ENERGI_BATUBARA_GCAL_PER_T = 4.2  # Gcal per t coal
HARGA_ENERGI_BATUBARA = 357_000  # Rp per Gcal
HARGA_ENERGI_CANGKANG = 300_000  # Rp per Gcal


@dataclass(frozen=True)
class RingkasanPabrik:
    pabrik_asal: str
    jumlah_batch: int
    loading_t: float
    diterima_t: float

    @property
    def susut(self) -> float:
        return (self.loading_t - self.diterima_t) / self.loading_t if self.loading_t else 0.0


@dataclass(frozen=True)
class Operasional:
    jumlah_batch: int
    tonase_loading_t: float
    tonase_terkirim_t: float      # customer (settlement) weight
    susut: float                  # (loading - customer) / loading
    batch_susut_di_atas_standar: int
    dokumen_lengkap: int
    per_pabrik: list[RingkasanPabrik]

    @property
    def dokumen_lengkap_persen(self) -> float:
        return self.dokumen_lengkap / self.jumlah_batch if self.jumlah_batch else 0.0

    @property
    def rata_rata_batch_t(self) -> float:
        return self.tonase_terkirim_t / self.jumlah_batch if self.jumlah_batch else 0.0

    @property
    def susut_sesuai_standar(self) -> bool:
        return self.susut <= STANDAR_SUSUT


@dataclass(frozen=True)
class Keuangan:
    pendapatan: float
    biaya_cangkang: float
    biaya_logistik: float
    modal_kerja: float
    bagi_hasil: float             # this investor's profit share due for the period
    invoice_lunas: int
    invoice_total: int
    pendapatan_lunas: float
    rata_hari_bayar_maincon: float | None

    @property
    def laba_kotor(self) -> float:
        return self.pendapatan - self.biaya_cangkang - self.biaya_logistik

    @property
    def margin_kotor(self) -> float:
        return self.laba_kotor / self.pendapatan if self.pendapatan else 0.0

    @property
    def roic(self) -> float:
        """Gross profit / working capital, per 30-day period."""
        return self.laba_kotor / self.modal_kerja

    @property
    def cakupan(self) -> float:
        """Investor coverage = gross profit / profit-share amount."""
        return self.laba_kotor / self.bagi_hasil

    @property
    def piutang_berjalan(self) -> float:
        return self.pendapatan - self.pendapatan_lunas


@dataclass(frozen=True)
class Dampak:
    """Estimated environmental impact for a shell tonnage."""

    tonase_cangkang_t: float

    @property
    def batu_bara_t(self) -> float:
        return self.tonase_cangkang_t * NILAI_KALOR_CANGKANG / NILAI_KALOR_BATUBARA

    @property
    def co2_fosil_kotor_t(self) -> float:
        return self.batu_bara_t * FAKTOR_CO2_BATUBARA

    @property
    def co2_angkutan_t(self) -> float:
        return self.tonase_cangkang_t * JARAK_ANGKUT_KM * FAKTOR_EMISI_ANGKUTAN / 1000

    @property
    def co2_bersih_t(self) -> float:
        return self.co2_fosil_kotor_t - self.co2_angkutan_t

    @property
    def so2_t(self) -> float:
        return (
            self.batu_bara_t * KADAR_SULFUR_BATUBARA * FAKTOR_S_KE_SO2
            - self.tonase_cangkang_t * KADAR_SULFUR_CANGKANG * FAKTOR_S_KE_SO2
        )

    @property
    def penghematan_rp(self) -> float:
        return self.batu_bara_t * ENERGI_BATUBARA_GCAL_PER_T * (HARGA_ENERGI_BATUBARA - HARGA_ENERGI_CANGKANG)

    def porsi(self, rasio: float) -> "Dampak":
        """Impact attributed to a share of the operation (e.g. the investor's capital share)."""
        return Dampak(self.tonase_cangkang_t * rasio)


def hitung_operasional(batches: list[Batch]) -> Operasional:
    loading = sum(b.berat_loading_kg for b in batches)
    diterima = sum(b.berat_timbang_customer_kg for b in batches)
    kelompok: "OrderedDict[str, list[Batch]]" = OrderedDict()
    for b in sorted(batches, key=lambda b: b.pabrik_asal):
        kelompok.setdefault(b.pabrik_asal, []).append(b)
    per_pabrik = [
        RingkasanPabrik(
            pabrik_asal=nama,
            jumlah_batch=len(isi),
            loading_t=sum(b.berat_loading_kg for b in isi) / 1000,
            diterima_t=sum(b.berat_timbang_customer_kg for b in isi) / 1000,
        )
        for nama, isi in kelompok.items()
    ]
    return Operasional(
        jumlah_batch=len(batches),
        tonase_loading_t=loading / 1000,
        tonase_terkirim_t=diterima / 1000,
        susut=(loading - diterima) / loading if loading else 0.0,
        batch_susut_di_atas_standar=sum(1 for b in batches if b.susut > STANDAR_SUSUT),
        dokumen_lengkap=sum(1 for b in batches if b.dokumen_lengkap),
        per_pabrik=per_pabrik,
    )


def hitung_keuangan(batches: list[Batch], modal_kerja: float, bagi_hasil: float, per_tanggal: date) -> Keuangan:
    lunas = [b for b in batches if b.lunas_per(per_tanggal)]
    hari = [(b.tanggal_bayar_maincon - b.tanggal_loading).days for b in lunas]
    return Keuangan(
        pendapatan=sum(b.pendapatan for b in batches),
        biaya_cangkang=sum(b.biaya_cangkang for b in batches),
        biaya_logistik=sum(b.biaya_logistik for b in batches),
        modal_kerja=modal_kerja,
        bagi_hasil=bagi_hasil,
        invoice_lunas=len(lunas),
        invoice_total=len(batches),
        pendapatan_lunas=sum(b.pendapatan for b in lunas),
        rata_hari_bayar_maincon=sum(hari) / len(hari) if hari else None,
    )


def hitung_dampak(operasional: Operasional) -> Dampak:
    return Dampak(operasional.tonase_terkirim_t)
