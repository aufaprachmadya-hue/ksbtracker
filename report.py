#!/usr/bin/env python3
"""Laporan contoh KSB berdasarkan periode 30 hari."""

import argparse
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path

import yaml
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parent
D = Decimal
DISCLAIMER = "Contoh data; bukan laporan resmi. Proyeksi dan dampak adalah estimasi."
FIELDS = (
    "batch_id", "tanggal_loading", "pabrik_asal", "berat_loading_kg",
    "berat_timbang_customer_kg", "harga_jual_per_kg", "harga_beli_per_kg",
    "biaya_logistik", "no_invoice", "tanggal_bayar_maincon", "status_dokumen",
)


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def payment_status(due, deadline, paid):
    if paid is None:
        return "Belum dibayar"
    if paid <= due:
        return "Tepat waktu"
    if paid <= deadline:
        return "Masa tenggang"
    return "Terlambat"


def payment_schedule(config):
    principal = D(str(config["pokok_investasi"]))
    rate = D(str(config["porsi_bagi_hasil"]))
    count = int(config["jumlah_periode"])
    if principal <= 0 or rate != D("0.03") or count != 12:
        raise ValueError("Pokok harus positif, porsi harus 0.03, dan jumlah periode harus 12.")
    start = as_date(config["tanggal_dana_diterima"])
    payments = config.get("pembayaran") or {}
    if any(not isinstance(key, int) or key < 1 or key > count for key in payments):
        raise ValueError("Nomor pembayaran harus berupa bilangan bulat 1–12.")
    schedule = []
    for period in range(1, count + 1):
        due = start + timedelta(days=30 * period)
        deadline = due + timedelta(days=7)
        paid = as_date(payments[period]) if payments.get(period) else None
        if paid and paid < start:
            raise ValueError("Tanggal pembayaran tidak boleh sebelum dana diterima.")
        share = principal * rate
        returned = principal if period == 12 else D(0)
        schedule.append({
            "period": period, "due": due, "deadline": deadline, "paid": paid,
            "status": payment_status(due, deadline, paid), "share": share,
            "principal": returned, "total": share + returned,
        })
    return schedule


def read_batches(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or any(field not in reader.fieldnames for field in FIELDS):
            raise ValueError(f"Kolom CSV tidak lengkap: {path.name}")
        batches = list(reader)
    if not batches:
        raise ValueError(f"Tidak ada batch dalam {path.name}.")
    for row in batches:
        as_date(row["tanggal_loading"])
        if row["tanggal_bayar_maincon"]:
            as_date(row["tanggal_bayar_maincon"])
        for field in ("berat_loading_kg", "berat_timbang_customer_kg",
                      "harga_jual_per_kg", "harga_beli_per_kg", "biaya_logistik"):
            row[field] = D(row[field])
            if not row[field].is_finite() or row[field] < 0:
                raise ValueError(f"{field} harus berupa angka nonnegatif.")
        if row["berat_loading_kg"] <= 0 or row["status_dokumen"].lower() not in ("ya", "tidak"):
            raise ValueError("Berat loading harus positif dan status dokumen harus ya/tidak.")
    return batches


def calculate(batches, principal, share):
    loading = sum(row["berat_loading_kg"] for row in batches)
    delivered = sum(row["berat_timbang_customer_kg"] for row in batches)
    revenue = sum(row["berat_timbang_customer_kg"] * row["harga_jual_per_kg"] for row in batches)
    shell_cost = sum(row["berat_loading_kg"] * row["harga_beli_per_kg"] for row in batches)
    logistics = sum(row["biaya_logistik"] for row in batches)
    profit = revenue - shell_cost - logistics
    tonnage = delivered / 1000
    coal = tonnage * D(4000) / D(4200)
    fossil = coal * D("1.69")
    trucking = tonnage * 750 * D("0.08") / 1000
    return {
        "tonnage": tonnage, "shrinkage": (loading - delivered) / loading * 100,
        "batch_count": len(batches),
        "documents": D(sum(row["status_dokumen"].lower() == "ya" for row in batches)) / len(batches) * 100,
        "revenue": revenue, "shell_cost": shell_cost, "logistics": logistics,
        "profit": profit, "roic": profit / principal * 100, "coverage": profit / share,
        "coal": coal, "fossil": fossil, "trucking": trucking, "net": fossil - trucking,
        "so2": coal * D("0.004") * 2 - tonnage * D("0.001") * 2,
        "saving": coal * D("4.2") * (D(357000) - D(300000)),
    }


def number(value, places=2):
    return f"{value:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def rupiah(value):
    return "Rp" + number(value, 0)


def date_text(value):
    return value.strftime("%d-%m-%Y") if value else "–"


def schedule_table(schedule):
    rows = [["Periode", "Jatuh tempo", "Batas tenggang", "Tanggal bayar", "Status",
             "Bagi hasil", "Pokok kembali", "Total"]]
    for item in schedule:
        rows.append([str(item["period"]), date_text(item["due"]), date_text(item["deadline"]),
                     date_text(item["paid"]), item["status"], rupiah(item["share"]),
                     rupiah(item["principal"]), rupiah(item["total"])])
    return rows


def report_sections(period, config, batches, metrics, schedule):
    m = metrics
    item = schedule[period - 1]
    return [
        ("Ringkasan", [
            f"Investor: {config['nama_investor']} | Periode {period:02d}: "
            f"{date_text(item['due'] - timedelta(days=30))} sampai {date_text(item['due'] - timedelta(days=1))}",
            f"Pengiriman {number(m['tonnage'])} ton; laba kotor {rupiah(m['profit'])}; "
            f"bagi hasil periode {rupiah(item['share'])}.",
            DISCLAIMER,
        ]),
        ("Operasional", [
            f"Total pengiriman: {number(m['tonnage'])} ton; jumlah batch: {m['batch_count']}.",
            f"Susut: {number(m['shrinkage'])}% (standar ≤ 1%); dokumen lengkap: {number(m['documents'])}%.",
        ]),
        ("Keuangan", [
            f"Pendapatan: {rupiah(m['revenue'])}; biaya cangkang: {rupiah(m['shell_cost'])}; "
            f"biaya logistik: {rupiah(m['logistics'])}.",
            f"Laba kotor: {rupiah(m['profit'])}; ROIC: {number(m['roic'])}%; "
            f"cakupan investor: {number(m['coverage'])} kali.",
            "Pendapatan = berat timbang customer × harga jual; biaya cangkang = berat loading × harga beli. "
            "Laba kotor = pendapatan − biaya cangkang − logistik. "
            "ROIC = laba kotor / modal kerja (pokok investasi); cakupan = laba kotor / bagi hasil periode.",
        ]),
        ("Bagi Hasil", [
            "Bagi hasil 3% dari pokok per 30 hari, bukan per batch. Pokok kembali pada periode 12. "
            "Tanggal bayar dicatat hanya ketika seluruh kewajiban periode telah lunas.",
            schedule_table(schedule),
        ]),
        ("Dampak Lingkungan", [
            "Semua angka dampak berikut adalah estimasi. Karbon dari cangkang adalah karbon biogenik.",
            f"Batu bara tergantikan = ton cangkang × 4.000 / 4.200 = {number(m['coal'])} ton.",
            f"CO2 fosil dihindari = batu bara tergantikan × 1,69 = {number(m['fossil'])} ton "
            "(IPCC 2006, 96,1 kg CO2/GJ).",
            f"CO2 truk = ton cangkang × 750 km × 0,08 kg/ton-km / 1.000 = {number(m['trucking'])} ton; "
            f"CO2 bersih dihindari = CO2 fosil − CO2 truk = {number(m['net'])} ton.",
            f"SO2 dihindari = batu bara tergantikan × 0,004 × 2 − ton cangkang × 0,001 × 2 = {number(m['so2'])} ton.",
            f"Penghematan energi customer = batu bara tergantikan × 4,2 Gcal × "
            f"(Rp357.000 − Rp300.000) = {rupiah(m['saving'])}.",
        ]),
        ("Dokumen Batch", [[
            ["Batch", "Tanggal loading", "Pabrik asal", "Invoice", "Bayar maincon", "Dokumen lengkap"]
        ] + [[row["batch_id"], row["tanggal_loading"], row["pabrik_asal"], row["no_invoice"],
              row["tanggal_bayar_maincon"] or "–", row["status_dokumen"]] for row in batches]]),
    ]


def dashboard_sections(metrics, schedule, periods):
    return [
        ("Ringkasan Kumulatif", [
            f"Periode data: {', '.join(str(p) for p in periods)}.",
            f"Total pengiriman: {number(sum(m['tonnage'] for m in metrics))} ton.",
            f"Total laba kotor: {rupiah(sum(m['profit'] for m in metrics))}.",
            f"Total bagi hasil dibayar: {rupiah(sum(item['share'] for item in schedule if item['paid']))} "
            "(tidak termasuk pengembalian pokok).",
            f"Estimasi CO2 bersih dihindari: {number(sum(m['net'] for m in metrics))} ton.",
            DISCLAIMER,
        ]),
        ("Kalender Pembayaran 12 Periode", [schedule_table(schedule)]),
    ]


def write_html(path, title, sections):
    parts = ["""<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{font-family:Arial,sans-serif;background:#f4f7f3;color:#26382a;margin:0}
header{background:#2F5236;color:white;padding:1.5rem 5%;border-bottom:5px solid #E2B928}
main{max-width:1200px;margin:auto;padding:1rem} section{background:white;padding:1rem 1.5rem;
margin:1rem 0;border-left:5px solid #4E7A53;overflow-x:auto} h2{color:#2F5236}
table{border-collapse:collapse;width:100%;font-size:.85rem} th{background:#4E7A53;color:white}
td,th{padding:.45rem;border:1px solid #d5ded5;text-align:left} tr:nth-child(even){background:#f4f7f3}
.notice{color:#8A3B32;font-weight:bold}
</style></head><body><header><h1>""", escape(title), "</h1></header><main>"]
    for heading, content in sections:
        parts.append(f"<section><h2>{escape(heading)}</h2>")
        for block in content:
            if isinstance(block, str):
                parts.append(f'<p{chr(32) + "class=notice" if block == DISCLAIMER else ""}>{escape(block)}</p>')
            else:
                parts.append("<table><thead><tr>")
                parts.extend(f"<th>{escape(str(cell))}</th>" for cell in block[0])
                parts.append("</tr></thead><tbody>")
                for row in block[1:]:
                    parts.append("<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>")
                parts.append("</tbody></table>")
        parts.append("</section>")
    parts.append("</main></body></html>")
    path.write_text("".join(parts), encoding="utf-8")


def write_pdf(path, title, sections):
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=28, rightMargin=28,
                            topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="KSBTitle", parent=styles["Title"], textColor=colors.HexColor("#2F5236")))
    styles.add(ParagraphStyle(name="KSBHeading", parent=styles["Heading2"], textColor=colors.HexColor("#4E7A53")))
    styles.add(ParagraphStyle(name="KSBCell", fontName="Helvetica", fontSize=7, leading=9))
    story = [Paragraph(escape(title), styles["KSBTitle"]), Spacer(1, 10)]
    for heading, content in sections:
        story.append(Paragraph(escape(heading), styles["KSBHeading"]))
        for block in content:
            if isinstance(block, str):
                story.append(Paragraph(escape(block), styles["BodyText"]))
                story.append(Spacer(1, 5))
            else:
                cells = [[Paragraph(escape(str(cell)), styles["KSBCell"]) for cell in row] for row in block]
                table = Table(cells, repeatRows=1, colWidths=[doc.width / len(block[0])] * len(block[0]))
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2B928")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#4E7A53")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story.append(table)
                story.append(Spacer(1, 8))
    doc.build(story)


def main():
    parser = argparse.ArgumentParser(description="Buat laporan investor KSB per 30 hari.")
    parser.add_argument("--periode", type=int, required=True, choices=range(1, 13))
    args = parser.parse_args()
    with (ROOT / "config/investor.yaml").open(encoding="utf-8") as file:
        config = yaml.safe_load(file)
    schedule = payment_schedule(config)
    batches = read_batches(ROOT / f"data/periode_{args.periode:02d}.csv")
    principal = D(str(config["pokok_investasi"]))
    share = schedule[0]["share"]
    metrics = calculate(batches, principal, share)
    sections = report_sections(args.periode, config, batches, metrics, schedule)
    output = ROOT / "reports"
    output.mkdir(exist_ok=True)
    title = f"Laporan Bulanan KSB — Periode {args.periode:02d}"
    write_html(output / f"laporan_periode_{args.periode:02d}.html", title, sections)
    write_pdf(output / f"laporan_periode_{args.periode:02d}.pdf", title, sections)
    all_metrics, periods = [], []
    for period in range(1, 13):
        path = ROOT / f"data/periode_{period:02d}.csv"
        if path.exists():
            periods.append(period)
            all_metrics.append(calculate(read_batches(path), principal, share))
    write_html(output / "dashboard.html", "Dashboard Kumulatif KSB",
               dashboard_sections(all_metrics, schedule, periods))
    print(f"Laporan dan dashboard dibuat di {output}")


if __name__ == "__main__":
    main()
