from datetime import date, timedelta
from decimal import Decimal

import pytest

from report import calculate, dashboard_sections, payment_schedule, payment_status, read_batches


@pytest.fixture
def config():
    return {
        "pokok_investasi": 1_000_000_000,
        "tanggal_dana_diterima": date(2025, 1, 1),
        "porsi_bagi_hasil": 0.03,
        "jumlah_periode": 12,
        "pembayaran": {1: date(2025, 1, 31), 2: date(2025, 3, 5)},
    }


def test_schedule_every_30_days_and_seven_day_grace(config):
    schedule = payment_schedule(config)
    for period, item in enumerate(schedule, 1):
        assert item["due"] == config["tanggal_dana_diterima"] + timedelta(days=30 * period)
        assert item["deadline"] == item["due"] + timedelta(days=7)
        assert item["share"] == Decimal("30000000")
    assert schedule[0]["status"] == "Tepat waktu"
    assert schedule[1]["status"] == "Masa tenggang"
    assert schedule[2]["status"] == "Belum dibayar"


@pytest.mark.parametrize(("offset", "expected"), [
    (-1, "Tepat waktu"), (0, "Tepat waktu"), (1, "Masa tenggang"),
    (7, "Masa tenggang"), (8, "Terlambat"),
])
def test_payment_status_boundaries(offset, expected):
    due = date(2025, 1, 31)
    assert payment_status(due, due + timedelta(days=7), due + timedelta(days=offset)) == expected


def test_period_12_returns_principal(config):
    item = payment_schedule(config)[11]
    assert item["due"] == date(2025, 12, 27)
    assert item["deadline"] == date(2026, 1, 3)
    assert item["principal"] == Decimal("1000000000")
    assert item["total"] == Decimal("1030000000")


def test_calculations_and_paid_share_excludes_principal(config):
    batches = [{
        "berat_loading_kg": Decimal(1000), "berat_timbang_customer_kg": Decimal(990),
        "harga_jual_per_kg": Decimal(1300), "harga_beli_per_kg": Decimal(900),
        "biaya_logistik": Decimal(100000), "status_dokumen": "ya",
    }]
    result = calculate(batches, Decimal(1_000_000_000), Decimal(30_000_000))
    assert result["tonnage"] == Decimal("0.99")
    assert result["shrinkage"] == Decimal(1)
    assert result["profit"] == Decimal(287000)
    assert result["net"] == result["coal"] * Decimal("1.69") - Decimal("0.0594")
    config["pembayaran"][12] = date(2025, 12, 27)
    summary = dashboard_sections([result], payment_schedule(config), [1])[0][1]
    assert any("Rp90.000.000" in line for line in summary)


def test_sample_csv_and_grace_period(config):
    from report import ROOT

    for period in range(1, 4):
        batches = read_batches(ROOT / f"data/periode_{period:02d}.csv")
        result = calculate(batches, Decimal(1_000_000_000), Decimal(30_000_000))
        assert len(batches) == 105
        assert Decimal(2600) < result["tonnage"] < Decimal(2660)
    assert payment_schedule(config)[1]["status"] == "Masa tenggang"
