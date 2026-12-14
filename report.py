#!/usr/bin/env python3
"""Buat laporan investor KSB per periode 30 hari (PDF + HTML) dan dasbor kumulatif.

Contoh:
    python report.py --periode 3          # reports/laporan_periode_03.pdf + .html, lalu dasbor
    python report.py --semua              # semua periode yang punya data/periode_XX.csv
    python report.py --dashboard          # hanya reports/dashboard.html
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from ksb.data import DataError, parse_tanggal, periode_tersedia
from ksb.konfigurasi import muat_investor
from ksb.laporan import PdfEngineError, render_dashboard, render_laporan, tulis_pdf

AKAR = Path(__file__).resolve().parent


def _tanggal(teks: str) -> date:
    try:
        return parse_tanggal(teks)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


def buat_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Laporan investor PT Kita Sukses Bersama per periode 30 hari (contoh data).",
    )
    aksi = p.add_mutually_exclusive_group(required=True)
    aksi.add_argument("--periode", type=int, help="nomor periode 30 hari (1–12)")
    aksi.add_argument("--semua", action="store_true", help="buat laporan untuk semua periode yang ada datanya")
    aksi.add_argument("--dashboard", action="store_true", help="hanya buat reports/dashboard.html")
    p.add_argument("--config", default=str(AKAR / "config" / "investor.yaml"), help="file konfigurasi investor")
    p.add_argument("--data", default=str(AKAR / "data"), help="folder data CSV")
    p.add_argument("--output", default=str(AKAR / "reports"), help="folder hasil")
    p.add_argument("--tanggal-laporan", type=_tanggal, default=None,
                   help="tanggal posisi laporan (YYYY-MM-DD). Bawaan: batas masa tenggang periode (hari ke-30k+7)")
    p.add_argument("--tanpa-pdf", action="store_true", help="hanya buat HTML")
    p.add_argument("--pdf-engine", choices=["auto", "weasyprint", "chromium"], default="auto")
    p.add_argument("--tanpa-dashboard", action="store_true", help="jangan perbarui dashboard.html")
    return p


def main(argv: list[str] | None = None) -> int:
    args = buat_parser().parse_args(argv)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    pdf_gagal = False

    try:
        investor = muat_investor(args.config)
        if args.periode is not None:
            if not 1 <= args.periode <= investor.jumlah_periode:
                raise DataError([f"--periode harus 1–{investor.jumlah_periode}."])
            daftar = [args.periode]
        elif args.semua:
            daftar = [p for p in periode_tersedia(args.data) if p <= investor.jumlah_periode]
            if not daftar:
                raise DataError([f"Tidak ada file periode_XX.csv di {args.data}"])
        else:
            daftar = []

        for periode in daftar:
            html, hasil = render_laporan(investor, periode, args.data, args.tanggal_laporan)
            for pesan in hasil.peringatan:
                print(f"PERINGATAN periode {periode}: {pesan}", file=sys.stderr)
            nama = output / f"laporan_periode_{periode:02d}"
            nama.with_suffix(".html").write_text(html, encoding="utf-8")
            print(f"✓ {nama.with_suffix('.html')}")
            if not args.tanpa_pdf:
                try:
                    engine = tulis_pdf(html, nama.with_suffix(".pdf"), base_url=str(output), engine=args.pdf_engine)
                    print(f"✓ {nama.with_suffix('.pdf')}  ({engine})")
                except PdfEngineError as e:
                    pdf_gagal = True
                    print(f"✗ PDF tidak dibuat untuk periode {periode}:\n{e}", file=sys.stderr)

        if args.dashboard or not args.tanpa_dashboard:
            html = render_dashboard(investor, args.data, args.tanggal_laporan, folder_laporan=output)
            (output / "dashboard.html").write_text(html, encoding="utf-8")
            print(f"✓ {output / 'dashboard.html'}")
    except DataError as e:
        print("Data belum valid:", file=sys.stderr)
        for pesan in e.pesan:
            print(f"  - {pesan}", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 1

    if pdf_gagal:
        print(
            "\nHTML sudah dibuat. Untuk PDF, pasang WeasyPrint (pip install weasyprint; lihat README "
            "untuk pustaka sistem) atau Playwright (pip install playwright && playwright install chromium).",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
