from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable


def classify_limits(value: float, lower: float, upper: float) -> str | None:
    """Retorna 'Abaixo', 'Acima' ou None quando está dentro da faixa."""
    if value < lower:
        return "Abaixo"
    if value > upper:
        return "Acima"
    return None


def has_three_consecutive_rises(
    measurements: Iterable[dict],
    variable: str,
    required_rises: int = 3,
) -> bool:
    """Detecta aumentos estritamente consecutivos em dias corridos.

    Para três aumentos são necessárias quatro leituras: A < B < C < D.
    Datas ausentes, valores iguais ou quedas interrompem a sequência.
    """
    if required_rises < 1:
        raise ValueError("required_rises deve ser pelo menos 1")

    values = sorted(measurements, key=lambda item: item["measurement_date"])
    if len(values) < required_rises + 1:
        return False

    streak = 0
    previous = None
    previous_date = None

    for item in values:
        current_date = date.fromisoformat(str(item["measurement_date"]))
        current_value = float(item[variable])

        if previous is not None:
            expected_date = previous_date + timedelta(days=1)
            if current_date == expected_date and current_value > previous:
                streak += 1
            else:
                streak = 0

            if streak >= required_rises:
                return True

        previous = current_value
        previous_date = current_date

    return False


def missing_scheduled_dates(
    equipment: dict,
    existing_dates: set[str],
    start: date,
    end: date,
) -> list[date]:
    """Lista dias programados sem medição; dias futuros são ignorados pelo chamador."""
    weekdays = {int(value) for value in equipment["schedule_days"].split(",") if value != ""}
    missing = []
    current = start
    while current <= end:
        if current.weekday() in weekdays and current.isoformat() not in existing_dates:
            missing.append(current)
        current += timedelta(days=1)
    return missing
