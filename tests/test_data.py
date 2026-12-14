"""CSV and config validation."""

from pathlib import Path

import pytest

from ksb.data import KOLOM, DataError, muat_batch
from ksb.konfigurasi import muat_investor

HEADER = ",".join(KOLOM)
BARIS_OK = "B1,2027-03-05,PKS Mitra 1,25000,24800,1200,700,9500000,CONTOH/1,2027-03-30,ya"


def tulis(tmp_path: Path, *baris: str) -> Path:
    p = tmp_path / "periode_03.csv"
    p.write_text("\n".join([HEADER, *baris]) + "\n", encoding="utf-8")
    return p


def test_csv_valid(tmp_path):
    batches = muat_batch(tulis(tmp_path, BARIS_OK, "B2,05/03/2027,PKS Mitra 2,25100,24900,1200,690,9400000,,,tidak"))
    assert len(batches) == 2
    assert batches[1].tanggal_bayar_maincon is None and not batches[1].dokumen_lengkap


def test_pemisah_ribuan_ditolak(tmp_path):
    with pytest.raises(DataError) as e:
        muat_batch(tulis(tmp_path, BARIS_OK.replace("25000", "25.000")))
    assert "pemisah ribuan" in str(e.value)


def test_semua_galat_dilaporkan_sekaligus(tmp_path):
    with pytest.raises(DataError) as e:
        muat_batch(tulis(
            tmp_path,
            BARIS_OK.replace(",ya", ",mungkin"),
            BARIS_OK.replace("B1,", "B2,"),
            BARIS_OK.replace("B1,", "B3,").replace("2027-03-05", "kemarin"),
        ))
    pesan = e.value.pesan
    assert len(pesan) == 2
    assert "status_dokumen" in pesan[0] and "tanggal" in pesan[1]


def test_desimal_titik_diterima(tmp_path):
    (b,) = muat_batch(tulis(tmp_path, BARIS_OK.replace(",1200,", ",1200.5,")))
    assert b.harga_jual_per_kg == 1200.5


def test_batch_ganda_ditolak(tmp_path):
    with pytest.raises(DataError, match="ganda"):
        muat_batch(tulis(tmp_path, BARIS_OK, BARIS_OK))


def test_kolom_hilang(tmp_path):
    p = tmp_path / "periode_01.csv"
    p.write_text("batch_id,tanggal_loading\nB1,2027-01-04\n", encoding="utf-8")
    with pytest.raises(DataError, match="kolom wajib"):
        muat_batch(p)


def test_titik_koma_ditolak(tmp_path):
    p = tmp_path / "periode_01.csv"
    p.write_text(HEADER.replace(",", ";") + "\n", encoding="utf-8")
    with pytest.raises(DataError, match="koma"):
        muat_batch(p)


def test_konfigurasi_contoh_dimuat():
    inv = muat_investor(Path(__file__).resolve().parent.parent / "config" / "investor.yaml")
    assert inv.pokok_investasi == 1_000_000_000
    assert inv.jadwal()[0].bagi_hasil == 30_000_000
    assert inv.jumlah_periode == 12
    assert set(inv.pembayaran) == {1, 2, 3}


def test_porsi_salah_ditolak(tmp_path):
    p = tmp_path / "investor.yaml"
    p.write_text(
        "nama_investor: X\npokok_investasi: 1000000000\ntanggal_dana_diterima: 2027-01-04\n"
        "porsi_bagi_hasil: 3\njumlah_periode: 12\n",
        encoding="utf-8",
    )
    with pytest.raises(DataError, match="porsi_bagi_hasil"):
        muat_investor(p)
