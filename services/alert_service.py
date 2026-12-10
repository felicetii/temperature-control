from __future__ import annotations

import json

from database.db import connect, rows
from services.temperature_rules import classify_limits


def _trend_endings(records: list, variable: str, required_rises: int = 3) -> list:
    endings = []
    streak = 0
    previous_value = None
    previous_date = None
    window_values = []
    for item in records:
        current_value = float(item[variable])
        current_date = item["measurement_date"]
        if previous_value is not None:
            from datetime import date, timedelta
            consecutive = date.fromisoformat(current_date) == (
                date.fromisoformat(previous_date) + timedelta(days=1)
            )
            if consecutive and current_value > previous_value:
                streak += 1
                window_values.append(current_value)
            else:
                streak = 0
                window_values = [current_value]
            if streak == required_rises:
                endings.append((item["id"], window_values[-(required_rises + 1):]))
        else:
            window_values = [current_value]
        previous_value = current_value
        previous_date = current_date
    return endings


def _audit_alert(conn, alert_id: int, equipment_id: int, measurement_id: int,
                 kind: str, variable: str, title: str, description: str) -> None:
    after = {
        "equipment_id": equipment_id,
        "measurement_id": measurement_id,
        "kind": kind,
        "variable": variable,
        "title": title,
        "description": description,
    }
    conn.execute(
        """INSERT INTO audit_log(entity,entity_id,action,after_json,details)
           VALUES('Alerta',?,'Geração automática',?,?)""",
        (alert_id, json.dumps(after, ensure_ascii=False),
         "Alerta criado automaticamente pelas regras demonstrativas."),
    )


def refresh_equipment_alerts(equipment_id: int) -> None:
    equipment = rows("SELECT * FROM equipment WHERE id=?", (equipment_id,))
    if not equipment:
        return
    equipment = equipment[0]
    measurements = rows(
        """SELECT * FROM measurements WHERE equipment_id=?
           ORDER BY measurement_date, measurement_time, id""",
        (equipment_id,),
    )

    with connect() as conn:
        for measurement in measurements:
            for variable, label, low_key, high_key in (
                ("min_temp", "Temperatura mínima", "min_low", "min_high"),
                ("max_temp", "Temperatura máxima", "max_low", "max_high"),
            ):
                value = float(measurement[variable])
                situation = classify_limits(value, equipment[low_key], equipment[high_key])
                if situation:
                    limit = equipment[low_key] if situation == "Abaixo" else equipment[high_key]
                    title = f"{label} {situation.lower()} do limite"
                    description = (
                        f"Valor registrado: {value:.2f} °C. "
                        f"Limite aplicável: {limit:.2f} °C."
                    )
                    cursor = conn.execute(
                        """INSERT OR IGNORE INTO alerts
                           (equipment_id,measurement_id,kind,variable,severity,title,description)
                           VALUES(?,?,?,?,?,?,?)""",
                        (equipment_id, measurement["id"], "Limite", variable, "Crítico",
                         title, description),
                    )
                    if cursor.rowcount:
                        _audit_alert(conn, cursor.lastrowid, equipment_id,
                                     measurement["id"], "Limite", variable, title, description)

        for variable, label in (("min_temp", "Temperatura mínima"),
                                ("max_temp", "Temperatura máxima")):
            for measurement_id, values in _trend_endings(measurements, variable):
                sequence = " → ".join(f"{value:.2f} °C" for value in values)
                title = f"Tendência de elevação: {label}"
                description = (
                    f"Foram identificados três aumentos consecutivos em dias seguidos: {sequence}. "
                    "Alerta preventivo demonstrativo; avaliar o contexto."
                )
                cursor = conn.execute(
                    """INSERT OR IGNORE INTO alerts
                       (equipment_id,measurement_id,kind,variable,severity,title,description)
                       VALUES(?,?,?,?,?,?,?)""",
                    (equipment_id, measurement_id, "Tendência", variable, "Atenção",
                     title, description),
                )
                if cursor.rowcount:
                    _audit_alert(conn, cursor.lastrowid, equipment_id, measurement_id,
                                 "Tendência", variable, title, description)
        conn.commit()
