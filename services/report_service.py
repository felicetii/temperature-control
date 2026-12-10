from __future__ import annotations

import pandas as pd


REPORT_COLUMNS = {
    "equipment_code": "Código",
    "equipment_name": "Equipamento",
    "measurement_date": "Data da medição",
    "measurement_time": "Horário",
    "min_temp": "Temperatura mínima (°C)",
    "max_temp": "Temperatura máxima (°C)",
    "notes": "Observações",
}


def format_measurement_report(data: pd.DataFrame) -> pd.DataFrame:
    """Apresenta um relatório com cabeçalhos e datas no padrão brasileiro."""
    report = data.copy()
    if report.empty and len(report.columns) == 0:
        report = pd.DataFrame(columns=list(REPORT_COLUMNS))

    report = report.rename(columns=REPORT_COLUMNS)
    if "Data da medição" in report.columns and not report.empty:
        report["Data da medição"] = pd.to_datetime(
            report["Data da medição"], format="%Y-%m-%d", errors="coerce"
        ).dt.strftime("%d/%m/%Y")
    return report
