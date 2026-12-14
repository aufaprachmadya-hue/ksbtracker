# ksb-laporan-bulanan

Template laporan investor 30-harian untuk PT Kita Sukses Bersama (KSB), pemasok
cangkang sawit dari pabrik mitra di Sumatera Selatan ke boiler industri di Jawa
Barat sebagai pengganti batu bara. Investor mendanai modal kerja dan menerima
bagi hasil. Semua nama, invoice, angka, dan pembayaran di repositori ini fiktif;
tidak ada rekening bank, invoice asli, atau ketentuan kontrak pelanggan.

**Contoh data; bukan laporan resmi. Proyeksi dan dampak adalah estimasi.**

## Menjalankan

Gunakan Python 3.10 atau lebih baru:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python report.py --periode 3
python -m pytest -q
```

Perintah laporan membuat `reports/laporan_periode_03.html`,
`reports/laporan_periode_03.pdf`, dan `reports/dashboard.html`. Buka HTML di
browser. Folder `reports/` dibuat otomatis dan tidak disimpan dalam Git.
Dashboard menjumlahkan semua CSV periode 01–12 yang tersedia dan seluruh
pembayaran investor yang tercatat, terlepas dari periode yang dipilih. Bagi
hasil kumulatif tidak termasuk pengembalian pokok. Data contoh tersedia untuk
tiga periode, masing-masing 105 batch dan sekitar 2.630 ton.

## Mengisi data

Edit `config/investor.yaml`: isi nama, pokok investasi positif dan
`tanggal_dana_diterima` (format `YYYY-MM-DD`). Hari dana diterima adalah hari 0.
Template ini menetapkan `porsi_bagi_hasil: 0.03` dan `jumlah_periode: 12`.
Isi `pembayaran` dengan pasangan nomor periode dan tanggal pembayaran **investor**
(`YYYY-MM-DD`). Jangan isi tanggal sampai seluruh kewajiban periode tersebut
lunas, termasuk pokok pada periode 12; pembayaran sebagian belum didukung.
Tanpa tanggal, statusnya `Belum dibayar`, bukan klasifikasi keterlambatan.

Buat `data/periode_XX.csv` untuk setiap periode, satu baris per batch, dengan
header seperti contoh berikut (UTF-8; pemisah koma; angka tanpa pemisah ribuan):

```csv
batch_id,tanggal_loading,pabrik_asal,berat_loading_kg,berat_timbang_customer_kg,harga_jual_per_kg,harga_beli_per_kg,biaya_logistik,no_invoice,tanggal_bayar_maincon,status_dokumen
P01-B001,2025-01-01,Pabrik Contoh,25200,25050,1300,900,4000000,CONTOH-01-001,2025-01-21,ya
```

- Berat dalam kg, harga dalam rupiah/kg, dan biaya logistik dalam rupiah per
  batch. Gunakan titik sebagai desimal jika perlu; berat loading harus positif.
- Tanggal loading dan tanggal bayar maincon berformat `YYYY-MM-DD`; tanggal
  bayar maincon boleh kosong. Tanggal ini **bukan** tanggal pembayaran investor.
- `status_dokumen` adalah `ya` hanya jika BAP, BAST, dan invoice semuanya
  lengkap; jika tidak, isi `tidak`.
- Masukkan hanya batch dalam rentang 30 hari periode yang bersangkutan: periode
  pertama hari 0–29, kedua hari 30–59, dan seterusnya. Jangan menaruh data
  nyata atau rahasia di repositori template.

## Jadwal dan rumus

- Bagi hasil per periode = 3% × pokok, dibayar setiap 30 hari, **bukan per
  batch atau siklus truk**. Jatuh tempo hari ke-30, 60, ... 360; batas tenggang
  tujuh hari kemudian (hari ke-37, 67, ... 367). Periode 12 juga mengembalikan
  seluruh pokok pada jadwal yang sama.
- Dibayar paling lambat pada jatuh tempo: `Tepat waktu`; setelah jatuh tempo
  sampai batas tenggang: `Masa tenggang`; setelah batas tenggang: `Terlambat`.
- Tonase = total berat timbang customer / 1.000. Susut = (total berat loading −
  total berat timbang customer) / total berat loading × 100%, standar ≤ 1%.
  Persentase dokumen lengkap = jumlah batch lengkap / jumlah batch × 100%.
- Pendapatan = jumlah (berat timbang customer × harga jual/kg). Biaya cangkang =
  jumlah (berat loading × harga beli/kg). Laba kotor = pendapatan − biaya
  cangkang − biaya logistik. ROIC = laba kotor / modal kerja (diasumsikan sama
  dengan pokok investasi); cakupan investor = laba kotor / bagi hasil periode.

Estimasi dampak menggunakan tonase yang diterima customer:

- Batu bara tergantikan (ton) = ton cangkang × 4.000 / 4.200 (kcal/kg).
- CO2 fosil dihindari (ton) = batu bara tergantikan × 1,69 (IPCC 2006,
  96,1 kg CO2/GJ); CO2 truk (ton) = ton cangkang × 750 km ×
  0,08 kg/ton-km / 1.000; CO2 bersih dihindari = CO2 fosil − CO2 truk.
- SO2 dihindari (ton) = batu bara tergantikan × 0,004 × 2 − ton cangkang ×
  0,001 × 2.
- Penghematan energi customer (Rp) = batu bara tergantikan × 4,2 Gcal ×
  (Rp357.000 − Rp300.000).

Perhitungan tersebut merupakan pendekatan, bukan pengukuran emisi aktual.
Karbon dari pembakaran cangkang adalah karbon biogenik.
