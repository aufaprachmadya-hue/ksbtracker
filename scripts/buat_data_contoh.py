#!/usr/bin/env python3
"""Generate the SAMPLE delivery data in data/periode_01..03.csv.

Fixed random seed, so the output is reproducible. All values are illustrative:
mill names are anonymised, invoice numbers are marked CONTOH, prices are not
real contract terms.

    python scripts/buat_data_contoh.py
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from ksb.data import KOLOM  # noqa: E402

HARI_0 = date(2027, 1, 4)          # must match config/investor.yaml
SNAPSHOT = date(2027, 4, 11)       # data as recorded on this date (deadline of period 3)
BATCH_PER_PERIODE = {1: 104, 2: 106, 3: 105}
HARGA_JUAL = 1200                  # Rp/kg delivered, sample only

# (name, purchase price Rp/kg, logistics cost per batch Rp, weight in mix)
PABRIK = [
    ("PKS Mitra 1 (Muara Enim)", 700, 9_700_000, 22),
    ("PKS Mitra 2 (OKI)", 690, 9_500_000, 20),
    ("PKS Mitra 3 (Banyuasin)", 710, 9_300_000, 18),
    ("PKS Mitra 4 (Lahat)", 695, 10_100_000, 15),
    ("PKS Mitra 5 (Musi Banyuasin)", 705, 9_600_000, 15),
    ("PKS Mitra 6 (PALI)", 700, 9_900_000, 10),
]


def buat_periode(periode: int, rng: random.Random, nomor_invoice: list[int]) -> list[dict]:
    n = BATCH_PER_PERIODE[periode]
    mulai = HARI_0 + timedelta(days=30 * (periode - 1))
    urutan_harian: dict[date, int] = {}
    baris = []
    for i in range(n):
        tgl = mulai + timedelta(days=i * 30 // n)
        urutan_harian[tgl] = urutan_harian.get(tgl, 0) + 1
        nama, harga_beli, logistik, _ = rng.choices(PABRIK, weights=[p[3] for p in PABRIK])[0]

        loading = round(min(26_800, max(24_000, rng.gauss(25_300, 450))) / 10) * 10
        susut = min(0.0135, max(0.003, rng.gauss(0.0085, 0.0017)))
        diterima = round(loading * (1 - susut) / 10) * 10
        biaya_logistik = round((logistik + rng.gauss(0, 150_000)) / 10_000) * 10_000

        tiba = tgl + timedelta(days=rng.randint(3, 7))
        tgl_invoice = tiba + timedelta(days=rng.randint(0, 2))
        ada_invoice = tgl_invoice <= SNAPSHOT
        # A few batches wait for a revised BAST; recent ones are not invoiced yet.
        dokumen_lengkap = ada_invoice and rng.random() > 0.03
        no_invoice = ""
        if ada_invoice:
            nomor_invoice[0] += 1
            no_invoice = f"CONTOH/INV/{tgl_invoice:%y%m}/{nomor_invoice[0]:04d}"
        bayar = tgl_invoice + timedelta(days=rng.randint(14, 24))
        tgl_bayar = bayar.isoformat() if dokumen_lengkap and bayar <= SNAPSHOT else ""

        baris.append(
            {
                "batch_id": f"B{tgl:%y%m%d}-{urutan_harian[tgl]:02d}",
                "tanggal_loading": tgl.isoformat(),
                "pabrik_asal": nama,
                "berat_loading_kg": loading,
                "berat_timbang_customer_kg": diterima,
                "harga_jual_per_kg": HARGA_JUAL,
                "harga_beli_per_kg": harga_beli,
                "biaya_logistik": biaya_logistik,
                "no_invoice": no_invoice,
                "tanggal_bayar_maincon": tgl_bayar,
                "status_dokumen": "ya" if dokumen_lengkap else "tidak",
            }
        )
    return baris


def main() -> None:
    rng = random.Random(2027)
    nomor_invoice = [0]
    for periode in BATCH_PER_PERIODE:
        baris = buat_periode(periode, rng, nomor_invoice)
        path = AKAR / "data" / f"periode_{periode:02d}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=KOLOM)
            w.writeheader()
            w.writerows(baris)
        ton = sum(b["berat_timbang_customer_kg"] for b in baris) / 1000
        print(f"{path.relative_to(AKAR)}: {len(baris)} batch, {ton:,.1f} t diterima pelanggan")


if __name__ == "__main__":
    main()
