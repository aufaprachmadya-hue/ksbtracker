"""Assemble the period report and the cumulative dashboard, render HTML and PDF."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import format as fmt
from . import hitung
from .data import STANDAR_SUSUT, Batch, muat_batch, muat_catatan, path_periode, periksa_batch, periode_tersedia
from .grafik import Titik, grafik_kolom
from .hitung import Dampak, Keuangan, Operasional
from .jadwal import (
    STATUS_LUNAS,
    JadwalPeriode,
    ambil_periode,
    ikon_status,
    kelas_status,
    klasifikasi_status,
)
from .konfigurasi import Investor

FOLDER_TEMPLAT = Path(__file__).parent / "templates"


@dataclass
class HasilPeriode:
    """Everything calculated for one 30-day period."""

    jadwal: JadwalPeriode
    batches: list[Batch]
    operasional: Operasional
    keuangan: Keuangan
    dampak: Dampak
    peringatan: list[str]

    @property
    def periode(self) -> int:
        return self.jadwal.periode


def hitung_periode(investor: Investor, periode: int, data_dir: str | Path, per_tanggal: date) -> HasilPeriode:
    jp = ambil_periode(investor.jadwal(), periode)
    batches = sorted(muat_batch(path_periode(data_dir, periode)), key=lambda b: (b.tanggal_loading, b.batch_id))
    ops = hitung.hitung_operasional(batches)
    return HasilPeriode(
        jadwal=jp,
        batches=batches,
        operasional=ops,
        keuangan=hitung.hitung_keuangan(batches, investor.modal_kerja_total, jp.bagi_hasil, per_tanggal),
        dampak=hitung.hitung_dampak(ops),
        peringatan=periksa_batch(batches, jp.tanggal_mulai, jp.tanggal_akhir),
    )


def baris_bagi_hasil(investor: Investor, per_tanggal: date, periode_sorot: int | None = None) -> list[dict]:
    """One row per 30-day period: due date, deadline, amount, paid date and status."""
    baris = []
    for jp in investor.jadwal():
        bayar = investor.pembayaran.get(jp.periode)
        tgl = bayar.tanggal_bayar if bayar and bayar.tanggal_bayar <= per_tanggal else None
        status = klasifikasi_status(jp, tgl, per_tanggal)
        baris.append(
            {
                "jadwal": jp,
                "tanggal_bayar": tgl,
                "hari_bayar": jp.hari_ke(tgl) if tgl else None,
                "referensi": bayar.referensi if tgl else "",
                "status": status,
                "kelas": kelas_status(status),
                "ikon": ikon_status(status),
                "lunas": status in STATUS_LUNAS,
                "sorot": jp.periode == periode_sorot,
            }
        )
    return baris


def ringkasan_bagi_hasil(baris: list[dict]) -> dict:
    lunas = [b for b in baris if b["lunas"]]
    return {
        "dibayar": sum(b["jadwal"].total for b in lunas),
        "bagi_hasil_dibayar": sum(b["jadwal"].bagi_hasil for b in lunas),
        "periode_lunas": len(lunas),
        "jumlah_periode": len(baris),
        "per_status": {s: sum(1 for b in lunas if b["status"] == s) for s in STATUS_LUNAS},
        "sisa": sum(b["jadwal"].total for b in baris if not b["lunas"]),
        "total_kewajiban": sum(b["jadwal"].total for b in baris),
    }


def _lingkungan() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(FOLDER_TEMPLAT)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(
        angka=fmt.angka,
        rupiah=fmt.rupiah,
        rupiah_ringkas=fmt.rupiah_ringkas,
        persen=fmt.persen,
        kali=fmt.kali,
        tanggal=fmt.tanggal,
        tanggal_pendek=fmt.tanggal_pendek,
        rentang=lambda jp: fmt.rentang_tanggal(jp.tanggal_mulai, jp.tanggal_akhir),
    )
    env.globals.update(STANDAR_SUSUT=STANDAR_SUSUT, h=hitung)
    return env


def _ton(x: float) -> str:
    return fmt.angka(x, 0) + " t"


def _sumbu_ton(x: float) -> str:
    return fmt.angka(x / 1000, 0) + " rb" if x >= 10_000 else fmt.angka(x, 0)


def _sumbu_rp(x: float) -> str:
    if x == 0:
        return "Rp0"
    if x >= 1e9:
        return "Rp" + fmt.angka(x / 1e9, 1 if x % 1e9 else 0) + " M"
    return "Rp" + fmt.angka(x / 1e6, 0) + " jt"


def teks_porsi(investor: Investor) -> str:
    """Profit-share rate as text, e.g. '3%' or '2,5%'."""
    nilai = float(investor.porsi_bagi_hasil * 100)
    if nilai.is_integer():
        return fmt.angka(nilai, 0) + "%"
    return fmt.angka(nilai, 2).rstrip("0").rstrip(",") + "%"


def default_per_tanggal(investor: Investor, periode: int) -> date:
    """Default report date for a period: its grace deadline (day 30k + 7)."""
    return ambil_periode(investor.jadwal(), periode).tenggat


def render_laporan(
    investor: Investor,
    periode: int,
    data_dir: str | Path,
    per_tanggal: date | None = None,
    tautan_dasbor: str | None = "dashboard.html",
) -> tuple[str, HasilPeriode]:
    """Render the period report to an HTML string.

    tautan_dasbor: href of the dashboard for the on-screen navigation bar (None hides the bar).
    """
    per_tanggal = per_tanggal or default_per_tanggal(investor, periode)
    hasil = hitung_periode(investor, periode, data_dir, per_tanggal)

    # History for the impact chart: every earlier period that has data.
    riwayat = []
    for p in periode_tersedia(data_dir):
        if p < periode and p <= investor.jumlah_periode:
            riwayat.append(hitung_periode(investor, p, data_dir, per_tanggal))
    riwayat.append(hasil)

    grafik_co2 = grafik_kolom(
        [
            Titik(f"P{h.periode}", h.dampak.co2_bersih_t, sorot=h.periode == periode,
                  tip=f"Periode {h.periode}: {_ton(h.dampak.co2_bersih_t)} CO₂ (estimasi)")
            for h in riwayat
        ],
        format_sumbu=_sumbu_ton,
        format_label=_ton,
        deskripsi="CO2 fosil bersih dihindari per periode, ton, estimasi",
        label="sorot",
        lebar=360,
        tinggi=190,
    )

    baris = baris_bagi_hasil(investor, per_tanggal, periode_sorot=periode)
    jadwal = investor.jadwal()
    berikut = jadwal[periode] if periode < len(jadwal) else None

    html = _lingkungan().get_template("laporan.html").render(
        investor=investor,
        hasil=hasil,
        jp=hasil.jadwal,
        ops=hasil.operasional,
        keu=hasil.keuangan,
        dampak=hasil.dampak,
        dampak_porsi=hasil.dampak.porsi(investor.porsi_dampak),
        baris_bagi_hasil=baris,
        ringkas_bh=ringkasan_bagi_hasil(baris),
        bh_ini=baris[periode - 1],
        berikut=berikut,
        per_tanggal=per_tanggal,
        hari_laporan=hasil.jadwal.hari_ke(per_tanggal),
        catatan=muat_catatan(data_dir, periode),
        grafik_co2=grafik_co2,
        riwayat=riwayat,
        porsi_teks=teks_porsi(investor),
        tautan_dasbor=tautan_dasbor,
        periode_lain=[p for p in periode_tersedia(data_dir) if p <= investor.jumlah_periode],
    )
    return html, hasil


def render_dashboard(investor: Investor, data_dir: str | Path, per_tanggal: date | None = None, folder_laporan: Path | None = None) -> str:
    """Render the cumulative dashboard across every period that has data."""
    daftar = [p for p in periode_tersedia(data_dir) if p <= investor.jumlah_periode]
    if not daftar:
        raise FileNotFoundError(f"Tidak ada file periode_XX.csv di {data_dir}")
    per_tanggal = per_tanggal or default_per_tanggal(investor, max(daftar))
    semua = [hitung_periode(investor, p, data_dir, per_tanggal) for p in daftar]
    baris = baris_bagi_hasil(investor, per_tanggal)
    ringkas_bh = ringkasan_bagi_hasil(baris)

    label_periode = [f"P{jp.periode}" for jp in investor.jadwal()]
    per_periode = {h.periode: h for h in semua}

    def deret(fungsi):
        return [fungsi(per_periode[p]) if p in per_periode else None for p in range(1, investor.jumlah_periode + 1)]

    ton = deret(lambda h: h.operasional.tonase_terkirim_t)
    laba = deret(lambda h: h.keuangan.laba_kotor)
    co2_kum, total = [], 0.0
    for p in range(1, investor.jumlah_periode + 1):
        if p in per_periode:
            total += per_periode[p].dampak.co2_bersih_t
        co2_kum.append(total if p <= max(daftar) else None)
    bh_kum, total = [], 0.0
    terakhir_lunas = max((b["jadwal"].periode for b in baris if b["lunas"]), default=0)
    for b in baris:
        if b["lunas"]:
            total += b["jadwal"].bagi_hasil
        bh_kum.append(total if b["jadwal"].periode <= terakhir_lunas else None)

    bagi_hasil = investor.jadwal()[0].bagi_hasil
    grafik = {
        "tonase": grafik_kolom(
            [Titik(lbl, v, tip=f"Periode {i + 1}: {fmt.angka(v, 1)} t" if v is not None else "")
             for i, (lbl, v) in enumerate(zip(label_periode, ton))],
            format_sumbu=_sumbu_ton, format_label=_ton, label="terakhir",
            deskripsi="Tonase cangkang diterima pelanggan per periode",
        ),
        "laba": grafik_kolom(
            [Titik(lbl, v, tip=f"Periode {i + 1}: {fmt.rupiah(v)}" if v is not None else "")
             for i, (lbl, v) in enumerate(zip(label_periode, laba))],
            format_sumbu=_sumbu_rp, format_label=fmt.rupiah_ringkas, label="terakhir",
            acuan=(bagi_hasil, "Bagi hasil per periode"),
            deskripsi="Laba kotor per periode dibandingkan kewajiban bagi hasil",
        ),
        "bagi_hasil": grafik_kolom(
            [Titik(lbl, v, tip=f"S.d. periode {i + 1}: {fmt.rupiah(v)}" if v is not None else "")
             for i, (lbl, v) in enumerate(zip(label_periode, bh_kum))],
            format_sumbu=_sumbu_rp, format_label=fmt.rupiah_ringkas, label="terakhir",
            acuan=(bagi_hasil * investor.jumlah_periode, f"Total {investor.jumlah_periode} periode"),
            deskripsi="Bagi hasil kumulatif yang sudah dibayar, di luar pengembalian pokok",
        ),
        "co2": grafik_kolom(
            [Titik(lbl, v, tip=f"S.d. periode {i + 1}: {fmt.angka(v, 0)} t CO₂ (estimasi)" if v is not None else "")
             for i, (lbl, v) in enumerate(zip(label_periode, co2_kum))],
            format_sumbu=_sumbu_ton, format_label=_ton, label="terakhir",
            deskripsi="CO2 fosil bersih dihindari, kumulatif, ton, estimasi",
        ),
    }

    total_dampak = Dampak(sum(h.operasional.tonase_terkirim_t for h in semua))
    laporan_ada = {}
    for h in semua:
        nama = f"laporan_periode_{h.periode:02d}"
        laporan_ada[h.periode] = {
            ext: f"{nama}.{ext}" for ext in ("html", "pdf")
            if folder_laporan is None or (Path(folder_laporan) / f"{nama}.{ext}").exists()
        }

    return _lingkungan().get_template("dashboard.html").render(
        investor=investor,
        semua=semua,
        baris_bagi_hasil=baris,
        ringkas_bh=ringkas_bh,
        per_tanggal=per_tanggal,
        hari_laporan=investor.jadwal()[0].hari_ke(per_tanggal),
        grafik=grafik,
        total_ton=sum(h.operasional.tonase_terkirim_t for h in semua),
        total_laba=sum(h.keuangan.laba_kotor for h in semua),
        total_batch=sum(h.operasional.jumlah_batch for h in semua),
        total_dampak=total_dampak,
        laporan_ada=laporan_ada,
    )


class PdfEngineError(RuntimeError):
    pass


def tulis_pdf(html: str, path: Path, base_url: str, engine: str = "auto") -> str:
    """Convert HTML to PDF with WeasyPrint, falling back to Chromium (Playwright)."""
    galat = []
    if engine in ("auto", "weasyprint"):
        try:
            from weasyprint import HTML  # noqa: WPS433 (optional dependency)
        except (ImportError, OSError) as e:
            galat.append(f"WeasyPrint tidak tersedia: {e}")
        else:
            HTML(string=html, base_url=base_url).write_pdf(str(path))
            return "weasyprint"
    if engine in ("auto", "chromium"):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as e:
            galat.append(f"Playwright (Chromium) tidak tersedia: {e}")
        else:
            try:
                with sync_playwright() as p:
                    # KSB_CHROMIUM_PATH lets you point at an existing Chrome/Chromium binary.
                    browser = p.chromium.launch(executable_path=os.environ.get("KSB_CHROMIUM_PATH") or None)
                    page = browser.new_page()
                    page.set_content(html, wait_until="load")
                    page.emulate_media(media="print")
                    page.pdf(path=str(path), prefer_css_page_size=True, print_background=True)
                    browser.close()
                return "chromium"
            except Exception as e:  # browser missing or failed to start
                galat.append(f"Chromium gagal dijalankan: {str(e).splitlines()[0]}")
    raise PdfEngineError("\n".join(galat))
