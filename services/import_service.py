from __future__ import annotations

import unicodedata
from datetime import date, datetime

import pandas as pd


HEADER_ALIASES = {
    "codigo": "equipment_code",
    "codigo_equipamento": "equipment_code",
    "codigo_do_equipamento": "equipment_code",
    "equipment_code": "equipment_code",
    "data_medicao": "measurement_date",
    "data_da_medicao": "measurement_date",
    "measurement_date": "measurement_date",
    "horario": "measurement_time",
    "measurement_time": "measurement_time",
    "temperatura_minima": "min_temp",
    "temperatura_minima_c": "min_temp",
    "min_temp": "min_temp",
    "temperatura_maxima": "max_temp",
    "temperatura_maxima_c": "max_temp",
    "max_temp": "max_temp",
    "observacao": "notes",
    "observacoes": "notes",
    "notes": "notes",
}


def normalize_measurement_columns(data: pd.DataFrame) -> pd.DataFrame:
    """Converte cabeçalhos em português ou inglês para nomes internos."""
    normalized_columns = []
    for column in data.columns:
        normalized = unicodedata.normalize("NFKD", str(column).strip().lower())
        normalized = "".join(
            char for char in normalized if not unicodedata.combining(char)
        )
        normalized = (
            normalized.replace("°", "")
            .replace("(", "")
            .replace(")", "")
            .replace(" ", "_")
        )
        normalized_columns.append(HEADER_ALIASES.get(normalized, normalized))

    result = data.copy()
    result.columns = normalized_columns
    return result


def parse_measurement_date(value: object) -> date:
    """Aceita datas ISO e brasileiras sem inverter dia e mês."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = str(value).strip()
    for date_format in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue

    raise ValueError(f"Data inválida: {text}. Use AAAA-MM-DD ou DD/MM/AAAA.")
