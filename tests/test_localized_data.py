from datetime import date

import pandas as pd

from services.import_service import normalize_measurement_columns, parse_measurement_date
from services.report_service import format_measurement_report


def test_import_accepts_portuguese_headers():
    source = pd.DataFrame(columns=[
        "Código",
        "Data da medição",
        "Horário",
        "Temperatura mínima (°C)",
        "Temperatura máxima (°C)",
        "Observações",
    ])

    normalized = normalize_measurement_columns(source)

    assert list(normalized.columns) == [
        "equipment_code",
        "measurement_date",
        "measurement_time",
        "min_temp",
        "max_temp",
        "notes",
    ]


def test_import_keeps_compatibility_with_english_headers():
    source = pd.DataFrame(columns=[
        "equipment_code",
        "measurement_date",
        "measurement_time",
        "min_temp",
        "max_temp",
        "notes",
    ])

    normalized = normalize_measurement_columns(source)

    assert list(normalized.columns) == list(source.columns)


def test_measurement_date_accepts_iso_and_brazilian_formats():
    assert parse_measurement_date("2026-12-09") == date(2026, 12, 9)
    assert parse_measurement_date("09/12/2026") == date(2026, 12, 9)


def test_report_uses_portuguese_headers_and_brazilian_date():
    source = pd.DataFrame([{
        "equipment_code": "CAM-001",
        "equipment_name": "Câmara fria Alfa",
        "measurement_date": "2026-12-09",
        "measurement_time": "08:00",
        "min_temp": -3.2,
        "max_temp": 5.1,
        "notes": "Dado de exemplo",
    }])

    report = format_measurement_report(source)

    assert list(report.columns) == [
        "Código",
        "Equipamento",
        "Data da medição",
        "Horário",
        "Temperatura mínima (°C)",
        "Temperatura máxima (°C)",
        "Observações",
    ]
    assert report.loc[0, "Data da medição"] == "09/12/2026"


def test_empty_report_keeps_portuguese_headers():
    report = format_measurement_report(pd.DataFrame())

    assert "Equipamento" in report.columns
    assert "Temperatura mínima (°C)" in report.columns
