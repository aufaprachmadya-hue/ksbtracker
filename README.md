# ksb-laporan-bulanan

> **Contoh data; bukan laporan resmi. Proyeksi dan dampak adalah estimasi.**

Templat pelacak laporan investor untuk **PT Kita Sukses Bersama (KSB)**, pemasok cangkang sawit
(*palm kernel shell*) dari pabrik kelapa sawit (PKS) mitra di Sumatera Selatan ke boiler industri di
Jawa Barat sebagai pengganti batu bara. Investor mendanai modal kerja dan menerima bagi hasil.

Setiap **periode 30 hari**, KSB mengirim satu laporan ke investor yang berisi:

1. **Operasional**: tonase, susut timbang, jumlah batch, kelengkapan dokumen
2. **Keuangan**: pendapatan, biaya, laba kotor, ROIC, rasio cakupan investor
3. **Bagi hasil**: jadwal 12 periode dengan jatuh tempo, batas masa tenggang, tanggal bayar, dan status
4. **Dampak lingkungan (estimasi)**: batu bara digantikan, CO₂ fosil dan SO₂ dihindari, penghematan energi pelanggan

Repo ini adalah **templat dengan data contoh**: tidak ada rekening bank, invoice, nama pelanggan, atau
syarat kontrak yang asli. Nama pabrik mitra disamarkan, nomor invoice diawali `CONTOH/`, dan harga hanya ilustrasi.

> Periode = **30 hari kalender sejak tanggal dana diterima**, bukan bulan kalender. "Laporan bulanan"
> di nama repo berarti satu laporan per periode 30 hari.

## Isi repo

```
report.py                    CLI: membuat laporan PDF + HTML dan dasbor
config/investor.yaml         konfigurasi investor + catatan pembayaran bagi hasil
data/periode_XX.csv          data pengiriman per periode (satu baris per batch)
data/catatan_periode_XX.yaml catatan manajemen per periode (opsional)
ksb/                         kode: jadwal.py (aturan tanggal), hitung.py (rumus),
                             data.py (validasi CSV), laporan.py, grafik.py, templates/
reports/                     hasil: laporan_periode_XX.pdf/.html, dashboard.html
scripts/buat_data_contoh.py  membuat ulang data contoh (seed tetap)
tests/                       tes pytest
```

Contoh hasil sudah tersedia di [`reports/`](reports/): laporan periode 1–3 (PDF dan HTML) dan
[`dashboard.html`](reports/dashboard.html). File HTML paling mudah dilihat setelah repo diunduh
(GitHub menampilkan kode HTML, bukan halamannya).

## Instalasi

Butuh Python 3.10 atau lebih baru.

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

```bash
pip install -r requirements-dev.txt
```

PDF dibuat dengan [WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html),
yang memerlukan pustaka Pango di sistem:

- **Linux** (Debian/Ubuntu): `sudo apt install libpango-1.0-0 libpangoft2-1.0-0` (biasanya sudah ada)
- **macOS**: `brew install pango`
- **Windows**: ikuti panduan instalasi WeasyPrint (bagian *Windows*), atau gunakan Chromium:
  `pip install playwright` lalu `playwright install chromium`, dan jalankan dengan `--pdf-engine chromium`.
  Jika Chrome/Chromium sudah terpasang, isi variabel lingkungan `KSB_CHROMIUM_PATH` dengan lokasi file program Chrome
  agar tidak perlu mengunduh browser lagi.

Tanpa mesin PDF, HTML tetap dibuat; gunakan `--tanpa-pdf` untuk melewati PDF.

## Cara menjalankan

```bash
python report.py --periode 3
```

Hasilnya `reports/laporan_periode_03.pdf`, `reports/laporan_periode_03.html`, dan `reports/dashboard.html`
yang diperbarui. Perintah lain:

```bash
python report.py --semua
```

```bash
python report.py --dashboard
```

```bash
python report.py --periode 3 --tanggal-laporan 2027-04-08
```

| Opsi | Keterangan |
|---|---|
| `--situs` | situs web statis di `docs/`: `index.html` (dasbor) dan laporan HTML semua periode yang saling bertaut |
| `--periode N` | laporan untuk periode N (1–12) dan perbarui dasbor |
| `--semua` | laporan untuk semua periode yang punya `data/periode_XX.csv` |
| `--dashboard` | hanya `reports/dashboard.html` (semua periode yang ada datanya) |
| `--tanggal-laporan` | tanggal posisi laporan. Bawaan: batas masa tenggang periode itu (hari ke-30N+7). Pembayaran bertanggal setelahnya dianggap belum terjadi. |
| `--config`, `--data`, `--output` | lokasi konfigurasi, folder data, dan folder hasil |
| `--tanpa-pdf`, `--pdf-engine` | lewati PDF, atau pilih `weasyprint` / `chromium` |

Kode keluar: `0` berhasil, `1` data atau konfigurasi belum valid (semua kesalahan ditampilkan sekaligus),
`2` HTML dibuat tetapi PDF gagal karena mesin PDF belum terpasang.

### Situs web

```bash
python report.py --situs
```

Membuat folder `docs/` berisi `index.html` (dasbor kumulatif) dan `laporan_periode_XX.html` untuk setiap
periode, dengan navigasi antarhalaman. Semua CSS, grafik, dan skrip ada di dalam file, sehingga folder ini
bisa diunggah apa adanya ke hosting statis mana pun. Situs hanya memuat HTML; PDF tetap dibuat dengan
`--periode` atau `--semua`.

**GitHub Pages.** Aktifkan sekali di *Settings → Pages*: *Source* = **Deploy from a branch**, pilih branch yang
berisi folder `docs/` dan folder **/docs**, lalu *Save*. Situs tampil di
`https://<nama-akun>.github.io/<nama-repo>/`. Situs ini **publik**: siapa pun yang punya alamatnya dapat
membukanya. Setelah data berubah, jalankan ulang `python report.py --situs`, commit folder `docs/`, lalu push.

## Cara mengisi CSV

Satu file per periode: `data/periode_01.csv`, `data/periode_02.csv`, dan seterusnya. Satu baris per batch
pengiriman. Batch masuk ke periode sesuai **tanggal loading**.

| Kolom | Isi | Contoh |
|---|---|---|
| `batch_id` | kode unik batch | `B270305-01` |
| `tanggal_loading` | tanggal muat di PKS (`YYYY-MM-DD` atau `DD/MM/YYYY`) | `2027-03-05` |
| `pabrik_asal` | nama PKS mitra | `PKS Mitra 3 (Banyuasin)` |
| `berat_loading_kg` | berat muat di PKS, kg | `25580` |
| `berat_timbang_customer_kg` | berat timbang ulang di pelanggan (dasar BAST dan invoice), kg | `25390` |
| `harga_jual_per_kg` | harga jual ke pelanggan, Rp/kg | `1200` |
| `harga_beli_per_kg` | harga beli di PKS, Rp/kg | `710` |
| `biaya_logistik` | total biaya angkut batch ini, Rp | `9300000` |
| `no_invoice` | nomor invoice (kosongkan jika belum terbit) | `CONTOH/INV/2703/0211` |
| `tanggal_bayar_maincon` | tanggal maincon membayar invoice (kosongkan jika belum) | `2027-03-31` |
| `status_dokumen` | `ya` jika BAP, BAST, dan invoice lengkap; selain itu `tidak` | `ya` |

Aturan pengisian:

- Simpan sebagai **CSV UTF-8 dengan pemisah koma**.
- Angka **tanpa pemisah ribuan**; desimal memakai titik. Tulis `25120`, bukan `25.120` atau `25,120`.
  Angka seperti `25.120` ditolak karena ambigu.
- Semua kesalahan (kolom hilang, tanggal salah, `batch_id` ganda, dll.) ditampilkan sekaligus beserta nomor barisnya.
- Peringatan (laporan tetap dibuat): tanggal loading di luar periode, berat pelanggan lebih besar dari berat
  loading, susut di atas 5%, atau berat loading di bawah 1.000 kg (mungkin tertulis dalam ton).

Catatan manajemen opsional per periode di `data/catatan_periode_XX.yaml`:

```yaml
catatan:
  - Volume stabil di sekitar 2.630 ton.
rencana:
  - Target volume 2.600–2.700 ton untuk periode berikutnya.
```

## Konfigurasi investor (`config/investor.yaml`)

| Kolom | Keterangan |
|---|---|
| `nama_investor`, `sapaan` | nama dan sapaan di laporan (mis. `Bapak/Ibu`) |
| `pokok_investasi` | pokok dalam Rupiah, angka bulat, mis. `1000000000` |
| `tanggal_dana_diterima` | hari ke-0 |
| `porsi_bagi_hasil` | `0.03` atau `"3%"`: 3% dari pokok per periode 30 hari |
| `jumlah_periode` | `12` |
| `modal_kerja_total` | total modal kerja operasi (termasuk dana investor) untuk ROIC dan porsi dampak; jika kosong = pokok |
| `mode_contoh` | `true` menampilkan tanda CONTOH dan penafian; ubah ke `false` untuk data asli |
| `pembayaran_bagi_hasil` | daftar `periode`, `tanggal_bayar`, `referensi` untuk setiap bagi hasil yang sudah ditransfer |

Untuk beberapa investor, buat satu file YAML per investor dan jalankan dengan `--config`.

## Aturan bagi hasil

- **Hari ke-0** = tanggal dana diterima.
- Bagi hasil **jatuh tempo setiap 30 hari**: hari ke-30, 60, 90 … 360.
- **Masa tenggang 7 hari** setelah setiap jatuh tempo: batas hari ke-37, 67, 97 … 367.
- **Jumlah per periode** = 3% × pokok (Rp30 juta per Rp1 miliar).
- **Periode ke-12** juga mengembalikan seluruh pokok (jatuh tempo hari ke-360, batas hari ke-367).
- Status per periode:
  - **Tepat waktu**: dibayar paling lambat pada tanggal jatuh tempo (hari ke-30 periode)
  - **Masa tenggang**: dibayar pada hari ke-31 s.d. 37 periode
  - **Terlambat**: dibayar setelah batas masa tenggang
  - Belum ada pembayaran: **Dijadwalkan** (belum jatuh tempo), **Belum dibayar (masa tenggang)**, atau **Belum dibayar (terlambat)**, tergantung tanggal laporan.
- Bagi hasil dihitung dan dibayar **per periode 30 hari**, tidak per batch pengiriman atau per siklus truk.
- Hari dihitung dengan hari kalender, bukan bulan. Contoh: dana diterima 31 Januari 2027, jatuh tempo pertama 2 Maret 2027.

Jendela operasional periode ke-N adalah hari ke-30(N−1) s.d. hari ke-(30N−1); bagi hasilnya jatuh tempo
pada hari ke-30N. Pada data contoh (hari ke-0 = 4 Januari 2027): periode 1 dibayar tepat pada jatuh tempo,
**periode 2 dibayar pada masa tenggang** (hari ke-64), dan periode 3 dibayar sebelum jatuh tempo.

## Rumus

**Operasional**

- Tonase terkirim = Σ `berat_timbang_customer_kg` ÷ 1.000
- Susut = (Σ berat loading − Σ berat timbang pelanggan) ÷ Σ berat loading; standar ≤ 1%
- Dokumen lengkap = batch dengan `status_dokumen = ya` ÷ jumlah batch

**Keuangan**

- Pendapatan = Σ berat timbang pelanggan × harga jual
- Biaya cangkang = Σ berat loading × harga beli
- Laba kotor = pendapatan − biaya cangkang − biaya logistik (sebelum overhead, pajak, dan biaya keuangan)
- ROIC per 30 hari = laba kotor ÷ modal kerja (`modal_kerja_total`)
- Rasio cakupan investor = laba kotor ÷ bagi hasil periode tersebut
- Piutang berjalan = pendapatan batch yang belum dibayar maincon per tanggal laporan

**Dampak lingkungan (semua angka estimasi)**

| Indikator | Rumus | Asumsi |
|---|---|---|
| Batu bara digantikan (t) | cangkang (t) × 4.000 ÷ 4.200 | cangkang ±4.000 kcal/kg; batu bara ICI-4 4.200 kcal/kg |
| CO₂ fosil dihindari, kotor (t) | batu bara digantikan × 1,69 | IPCC 2006: 96,1 kg CO₂/GJ × 4,2 Gcal/t × 4,1868 GJ/Gcal |
| CO₂ angkutan truk (t) | cangkang (t) × 750 km × 0,08 kg/ton-km ÷ 1.000 | jarak Sumatera Selatan–Jawa Barat ±750 km |
| CO₂ fosil dihindari, bersih (t) | kotor − angkutan | |
| SO₂ dihindari (t) | batu bara × 0,004 × 2 − cangkang × 0,001 × 2 | sulfur batu bara 0,4%, cangkang 0,1%; 2 = konversi S → SO₂ |
| Penghematan energi pelanggan (Rp) | batu bara × 4,2 Gcal × (Rp357.000 − Rp300.000) | harga energi per Gcal |

"Cangkang" = tonase yang diterima pelanggan. Porsi dampak investor = pokok ÷ modal kerja total.
CO₂ dari pembakaran cangkang adalah **karbon biogenik** (berasal dari siklus karbon tanaman sawit,
bukan dari cadangan fosil), sehingga dihitung terpisah dari CO₂ fosil. Pembakaran cangkang tetap
melepaskan CO₂; yang dihindari adalah CO₂ **fosil** dari batu bara, dikurangi emisi fosil angkutan truk.
Konstanta ada di [`ksb/hitung.py`](ksb/hitung.py).

## Tes

```bash
python -m pytest
```

Tes mencakup jadwal hari ke-30/37 untuk 12 periode, klasifikasi status (termasuk batas hari ke-30, 31, 37,
dan 38), periode 12 dengan pengembalian pokok, perhitungan berbasis hari (bukan bulan, termasuk tahun kabisat),
rumus operasional/keuangan/dampak, validasi CSV, dan pembuatan laporan dari data contoh.

## Membuat ulang data contoh

```bash
python scripts/buat_data_contoh.py
```

Menulis ulang `data/periode_01.csv` s.d. `periode_03.csv` (±2.630 ton per 30 hari, ±105 batch × ±25 ton).

## Penafian

**Contoh data; bukan laporan resmi. Proyeksi dan dampak adalah estimasi.** Seluruh angka dalam repo ini
ilustratif. Logo pada laporan hanya tanda teks; ganti dengan logo resmi bila diperlukan.
