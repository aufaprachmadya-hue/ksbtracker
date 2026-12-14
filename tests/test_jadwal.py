"""Date logic for the profit share: day-30/37 schedule, status, and period 12 with principal."""

from datetime import date, timedelta

import pytest

from ksb.jadwal import (
    BELUM_DIBAYAR_TENGGANG,
    BELUM_DIBAYAR_TERLAMBAT,
    DIJADWALKAN,
    MASA_TENGGANG,
    TEPAT_WAKTU,
    TERLAMBAT,
    ambil_periode,
    buat_jadwal,
    jumlah_bagi_hasil,
    klasifikasi_status,
    parse_porsi,
)

HARI_0 = date(2027, 1, 4)
POKOK = 1_000_000_000


@pytest.fixture
def jadwal():
    return buat_jadwal(HARI_0, POKOK, "0.03", 12)


# --- Schedule: day 30, 60 ... 360 and deadline day 37, 67 ... 367 ------------------------

def test_dua_belas_periode(jadwal):
    assert [j.periode for j in jadwal] == list(range(1, 13))


def test_jatuh_tempo_hari_ke_30_60_sampai_360(jadwal):
    assert [j.hari_jatuh_tempo for j in jadwal] == [30 * k for k in range(1, 13)]
    for j in jadwal:
        assert j.jatuh_tempo == HARI_0 + timedelta(days=30 * j.periode)


def test_batas_tenggang_hari_ke_37_67_sampai_367(jadwal):
    assert [j.hari_tenggat for j in jadwal] == [30 * k + 7 for k in range(1, 13)]
    for j in jadwal:
        assert j.tenggat == j.jatuh_tempo + timedelta(days=7)


def test_tanggal_contoh(jadwal):
    assert (jadwal[0].jatuh_tempo, jadwal[0].tenggat) == (date(2027, 2, 3), date(2027, 2, 10))
    assert (jadwal[1].jatuh_tempo, jadwal[1].tenggat) == (date(2027, 3, 5), date(2027, 3, 12))
    assert (jadwal[2].jatuh_tempo, jadwal[2].tenggat) == (date(2027, 4, 4), date(2027, 4, 11))
    assert (jadwal[11].jatuh_tempo, jadwal[11].tenggat) == (date(2027, 12, 30), date(2028, 1, 6))


def test_tidak_ada_siklus_pembayaran_kurang_dari_30_hari(jadwal):
    jarak = [(b.jatuh_tempo - a.jatuh_tempo).days for a, b in zip(jadwal, jadwal[1:])]
    assert jarak == [30] * 11
    assert (jadwal[0].jatuh_tempo - HARI_0).days == 30


def test_hitung_hari_bukan_bulan_kalender():
    # Funds received on 31 January: day 30 is 2 March, not "28 February" or "31 February".
    j = buat_jadwal(date(2027, 1, 31), POKOK)
    assert j[0].jatuh_tempo == date(2027, 3, 2)
    # Leap year: 15 Feb 2028 + 30 days = 16 March 2028 (29 days in February).
    j = buat_jadwal(date(2028, 2, 15), POKOK)
    assert j[0].jatuh_tempo == date(2028, 3, 16)


def test_jendela_operasional_30_hari_bersambung(jadwal):
    for j in jadwal:
        assert (j.tanggal_akhir - j.tanggal_mulai).days == 29
        assert j.tanggal_akhir + timedelta(days=1) == j.jatuh_tempo
    for a, b in zip(jadwal, jadwal[1:]):
        assert a.tanggal_akhir + timedelta(days=1) == b.tanggal_mulai


# --- Amounts and period 12 -----------------------------------------------------------------

def test_bagi_hasil_3_persen_dari_pokok(jadwal):
    assert all(j.bagi_hasil == 30_000_000 for j in jadwal)
    assert jumlah_bagi_hasil(2_500_000_000, "3%") == 75_000_000
    assert jumlah_bagi_hasil(1_234_567, 0.03) == 37_037  # 37.037,01 rounded to whole rupiah


def test_periode_12_termasuk_pokok(jadwal):
    p12 = jadwal[11]
    assert p12.pengembalian_pokok == POKOK
    assert p12.total == 30_000_000 + POKOK
    assert p12.hari_jatuh_tempo == 360 and p12.hari_tenggat == 367


def test_pokok_hanya_di_periode_terakhir(jadwal):
    assert all(j.pengembalian_pokok == 0 for j in jadwal[:11])
    assert sum(j.total for j in jadwal) == 12 * 30_000_000 + POKOK


def test_porsi_tidak_ambigu():
    assert parse_porsi("3%") == parse_porsi(0.03) == parse_porsi("0.03")
    with pytest.raises(ValueError):
        parse_porsi(3)  # 3 could mean 3% or 300%: rejected


def test_periode_di_luar_jadwal(jadwal):
    with pytest.raises(ValueError):
        ambil_periode(jadwal, 0)
    with pytest.raises(ValueError):
        ambil_periode(jadwal, 13)


# --- Status classification -----------------------------------------------------------------

@pytest.mark.parametrize(
    "hari_bayar, status",
    [
        (15, TEPAT_WAKTU),    # early
        (29, TEPAT_WAKTU),
        (30, TEPAT_WAKTU),    # on the due date
        (31, MASA_TENGGANG),  # first day of grace
        (34, MASA_TENGGANG),
        (37, MASA_TENGGANG),  # last day of grace
        (38, TERLAMBAT),      # after the deadline
        (60, TERLAMBAT),
    ],
)
def test_status_periode_1(jadwal, hari_bayar, status):
    p1 = jadwal[0]
    bayar = HARI_0 + timedelta(days=hari_bayar)
    assert klasifikasi_status(p1, bayar, per_tanggal=date(2030, 1, 1)) == status


@pytest.mark.parametrize("periode", range(1, 13))
def test_masa_tenggang_hari_31_sampai_37_setiap_periode(jadwal, periode):
    j = jadwal[periode - 1]
    mulai = HARI_0 + timedelta(days=30 * (periode - 1))
    jauh = date(2030, 1, 1)
    assert klasifikasi_status(j, mulai + timedelta(days=30), jauh) == TEPAT_WAKTU
    for hari in range(31, 38):
        assert klasifikasi_status(j, mulai + timedelta(days=hari), jauh) == MASA_TENGGANG
    assert klasifikasi_status(j, mulai + timedelta(days=38), jauh) == TERLAMBAT


def test_status_belum_dibayar_mengikuti_tanggal_laporan(jadwal):
    p1 = jadwal[0]
    assert klasifikasi_status(p1, None, date(2027, 2, 3)) == DIJADWALKAN            # day 30
    assert klasifikasi_status(p1, None, date(2027, 2, 4)) == BELUM_DIBAYAR_TENGGANG  # day 31
    assert klasifikasi_status(p1, None, date(2027, 2, 10)) == BELUM_DIBAYAR_TENGGANG  # day 37
    assert klasifikasi_status(p1, None, date(2027, 2, 11)) == BELUM_DIBAYAR_TERLAMBAT  # day 38


def test_pembayaran_setelah_tanggal_laporan_belum_dihitung(jadwal):
    p2 = jadwal[1]
    # Paid on day 64, but the report is dated day 62: not yet paid from the report's view.
    assert klasifikasi_status(p2, date(2027, 3, 9), date(2027, 3, 7)) == BELUM_DIBAYAR_TENGGANG
    assert klasifikasi_status(p2, date(2027, 3, 9), date(2027, 3, 9)) == MASA_TENGGANG


def test_periode_12_status(jadwal):
    p12 = jadwal[11]
    assert klasifikasi_status(p12, date(2027, 12, 30), date(2028, 2, 1)) == TEPAT_WAKTU
    assert klasifikasi_status(p12, date(2028, 1, 6), date(2028, 2, 1)) == MASA_TENGGANG
    assert klasifikasi_status(p12, date(2028, 1, 7), date(2028, 2, 1)) == TERLAMBAT
