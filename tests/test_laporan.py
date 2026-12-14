"""End-to-end rendering with the sample data."""

import re
from pathlib import Path

import pytest

from ksb.jadwal import MASA_TENGGANG, TEPAT_WAKTU
from ksb.konfigurasi import muat_investor
from ksb.laporan import baris_bagi_hasil, render_dashboard, render_laporan
import report

AKAR = Path(__file__).resolve().parent.parent
DATA = AKAR / "data"
LARANGAN = ["zero emission", "nol emisi", "emisi nol", "bebas emisi", "tanpa emisi", "zero-emission"]


@pytest.fixture(scope="module")
def investor():
    return muat_investor(AKAR / "config" / "investor.yaml")


@pytest.fixture(scope="module")
def laporan3(investor):
    html, hasil = render_laporan(investor, 3, DATA)
    return html, hasil


def test_data_contoh_sesuai_target(investor):
    for p in (1, 2, 3):
        _, hasil = render_laporan(investor, p, DATA)
        assert 2550 <= hasil.operasional.tonase_terkirim_t <= 2700  # ~2.630 t per 30 days
        assert 100 <= hasil.operasional.jumlah_batch <= 110          # ~105 batches
        assert 24 <= hasil.operasional.rata_rata_batch_t <= 26        # ~25 t each
        assert hasil.peringatan == []


def test_enam_bagian(laporan3):
    html, _ = laporan3
    for judul in ["Ringkasan", "Operasional", "Keuangan", "Bagi Hasil", "Dampak Lingkungan", "Dokumen Batch"]:
        assert re.search(rf'<h2 class="bagian[^"]*"><span class="no">\d</span>{judul}', html), judul


def test_satu_periode_dibayar_di_masa_tenggang(investor):
    baris = baris_bagi_hasil(investor, per_tanggal=investor.jadwal()[2].tenggat)
    status = [b["status"] for b in baris[:3]]
    assert status == [TEPAT_WAKTU, MASA_TENGGANG, TEPAT_WAKTU]


def test_tabel_bagi_hasil_dua_belas_periode(laporan3):
    html, _ = laporan3
    tabel = html.split('<table class="data bh">')[1].split("</table>")[0]
    assert len(re.findall(r"<tr class=\"(?:sorot)?\">", tabel)) == 12
    assert "+ pokok Rp1.000.000.000" in tabel


def test_bahasa_dampak(laporan3, investor):
    html, _ = laporan3
    dash = render_dashboard(investor, DATA)
    for teks in (html, dash, (AKAR / "README.md").read_text(encoding="utf-8")):
        rendah = teks.lower()
        assert not any(kata in rendah for kata in LARANGAN)
    assert "biogenik" in html and "estimasi" in html.lower()
    assert "Contoh data; bukan laporan resmi" in html


def test_cli_menulis_pdf_dan_html(tmp_path):
    pytest.importorskip("weasyprint")
    kode = report.main(["--periode", "3", "--output", str(tmp_path)])
    assert kode == 0
    assert (tmp_path / "laporan_periode_03.html").exists()
    assert (tmp_path / "laporan_periode_03.pdf").read_bytes()[:4] == b"%PDF"
    assert (tmp_path / "dashboard.html").exists()


def test_cli_periode_tanpa_data(tmp_path, capsys):
    kode = report.main(["--periode", "4", "--output", str(tmp_path), "--tanpa-pdf"])
    assert kode == 1
    assert "periode_04.csv" in capsys.readouterr().err


def test_cli_situs(tmp_path):
    folder = tmp_path / "site"
    assert report.main(["--situs", "--folder-situs", str(folder)]) == 0
    index = (folder / "index.html").read_text(encoding="utf-8")
    for p in (1, 2, 3):
        assert f'href="laporan_periode_0{p}.html"' in index
        laporan = (folder / f"laporan_periode_0{p}.html").read_text(encoding="utf-8")
        assert 'href="index.html"' in laporan  # link back to the dashboard
    assert ".pdf" not in index  # the site carries HTML only
    assert '<meta name="claude:search"' in index
