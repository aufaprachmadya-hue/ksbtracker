"""Operations, finance and impact formulas."""

from datetime import date

import pytest

from ksb.data import Batch
from ksb.hitung import Dampak, hitung_keuangan, hitung_operasional


def batch(i, loading, diterima, beli=700, jual=1200, logistik=9_500_000, bayar=None, lengkap=True):
    return Batch(
        batch_id=f"B{i}", tanggal_loading=date(2027, 3, 5), pabrik_asal="PKS Mitra 1 (Muara Enim)",
        berat_loading_kg=loading, berat_timbang_customer_kg=diterima, harga_jual_per_kg=jual,
        harga_beli_per_kg=beli, biaya_logistik=logistik, no_invoice=f"CONTOH/{i}",
        tanggal_bayar_maincon=bayar, dokumen_lengkap=lengkap,
    )


def test_operasional_susut_dan_dokumen():
    data = [batch(1, 25_000, 24_800), batch(2, 25_000, 24_700, lengkap=False)]
    ops = hitung_operasional(data)
    assert ops.jumlah_batch == 2
    assert ops.tonase_loading_t == pytest.approx(50.0)
    assert ops.tonase_terkirim_t == pytest.approx(49.5)
    assert ops.susut == pytest.approx(500 / 50_000)          # 1,0% -> still within standard
    assert ops.susut_sesuai_standar
    assert ops.batch_susut_di_atas_standar == 1              # batch 2: 1,2%
    assert ops.dokumen_lengkap_persen == pytest.approx(0.5)


def test_keuangan_laba_roic_cakupan():
    data = [batch(1, 25_000, 24_800, bayar=date(2027, 3, 30)), batch(2, 25_000, 24_750)]
    keu = hitung_keuangan(data, modal_kerja=2_700_000_000, bagi_hasil=30_000_000, per_tanggal=date(2027, 4, 11))
    assert keu.pendapatan == pytest.approx((24_800 + 24_750) * 1200)
    assert keu.biaya_cangkang == pytest.approx(50_000 * 700)
    assert keu.biaya_logistik == pytest.approx(19_000_000)
    assert keu.laba_kotor == pytest.approx(59_460_000 - 35_000_000 - 19_000_000)
    assert keu.roic == pytest.approx(keu.laba_kotor / 2_700_000_000)
    assert keu.cakupan == pytest.approx(keu.laba_kotor / 30_000_000)
    assert keu.invoice_lunas == 1
    assert keu.rata_hari_bayar_maincon == 25


def test_pembayaran_maincon_setelah_tanggal_laporan_masih_piutang():
    data = [batch(1, 25_000, 24_800, bayar=date(2027, 4, 20))]
    keu = hitung_keuangan(data, 2_700_000_000, 30_000_000, per_tanggal=date(2027, 4, 11))
    assert keu.invoice_lunas == 0
    assert keu.piutang_berjalan == pytest.approx(keu.pendapatan)


def test_dampak_sesuai_rumus():
    d = Dampak(1000.0)  # 1.000 t shell
    batu_bara = 1000 * 4000 / 4200
    assert d.batu_bara_t == pytest.approx(batu_bara)
    assert d.co2_fosil_kotor_t == pytest.approx(batu_bara * 1.69)
    assert d.co2_angkutan_t == pytest.approx(1000 * 750 * 0.08 / 1000)  # 60 t
    assert d.co2_bersih_t == pytest.approx(batu_bara * 1.69 - 60)
    assert d.so2_t == pytest.approx(batu_bara * 0.004 * 2 - 1000 * 0.001 * 2)
    assert d.penghematan_rp == pytest.approx(batu_bara * 4.2 * (357_000 - 300_000))


def test_dampak_cocok_dengan_contoh_pdf():
    # Sample report (Agustus 2027): 834,1 t shell -> 794 t coal, 4,7 t SO2, ±Rp190 juta saving.
    d = Dampak(834.1)
    assert round(d.batu_bara_t) == 794
    assert round(d.so2_t, 1) == 4.7
    assert round(d.penghematan_rp / 1e6) == 190


def test_porsi_dampak():
    assert Dampak(1000).porsi(0.25).batu_bara_t == pytest.approx(Dampak(250).batu_bara_t)
