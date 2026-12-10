from __future__ import annotations

from datetime import date, timedelta

from database.db import audit, connect
from services.alert_service import refresh_equipment_alerts


def seed_demo_data() -> None:
    """Cria dados inteiramente fictícios se o banco ainda estiver vazio."""
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        if count:
            return

        demo_equipment = [
            ("CAM-001", "Câmara fria Alfa", "Câmara fria", "Área demonstrativa A", -5.0, -1.0, 2.0, 8.0),
            ("GEL-002", "Geladeira Beta", "Geladeira", "Área demonstrativa B", 1.0, 4.0, 2.0, 8.0),
            ("CAM-003", "Câmara fria Gama", "Câmara fria", "Área demonstrativa C", -8.0, -2.0, -4.0, 3.0),
            ("GEL-004", "Geladeira Delta", "Geladeira", "Área demonstrativa D", 1.0, 5.0, 2.0, 8.0),
        ]
        ids = {}
        for item in demo_equipment:
            cursor = conn.execute(
                """INSERT INTO equipment(code,name,category,location,min_low,min_high,
                   max_low,max_high,schedule_days,active)
                   VALUES(?,?,?,?,?,?,?,?,?,1)""",
                (*item, "0,1,2,3,4,5,6"),
            )
            ids[item[0]] = cursor.lastrowid
        conn.commit()

    today = date.today()

    def values_for(code: str, index: int) -> tuple[float, float]:
        alternate = 0.08 if index % 2 else 0.0
        patterns = {
            "CAM-001": (-3.30 + alternate, 5.10 + alternate),
            "GEL-002": (2.20 + alternate, 5.00 + alternate),
            "CAM-003": (-5.40 + alternate, -1.50 + alternate),
        }
        if code in patterns:
            return patterns[code]
        # Uma sequência de três elevações consecutivas (quatro medições)
        # e um único desvio de limite, para demonstrar os dois alertas.
        maximum = 8.80 if index == 15 else {
            26: 4.80, 27: 5.10, 28: 5.40
        }.get(index, 4.50)
        return 2.50 + alternate, maximum

    for code, equipment_id in ids.items():
        for index in range(30):
            day = today - timedelta(days=29 - index)
            minimum, maximum = values_for(code, index)
            # Uma lacuna fictícia para demonstrar a identificação de ausência.
            if code == "CAM-003" and day == today - timedelta(days=2):
                continue
            with connect() as conn:
                cursor = conn.execute(
                    """INSERT OR IGNORE INTO measurements
                       (equipment_id,measurement_date,measurement_time,min_temp,max_temp,notes)
                       VALUES(?,?,?,?,?,?)""",
                    (equipment_id, day.isoformat(), "08:00",
                     round(minimum, 2), round(maximum, 2), "Dado demonstrativo fictício"),
                )
                measurement_id = cursor.lastrowid
                conn.commit()
            if measurement_id:
                audit("Medição", measurement_id, "Criação demonstrativa",
                      after={"equipment": code, "date": day.isoformat(),
                             "min_temp": round(minimum, 2), "max_temp": round(maximum, 2)})

    for equipment_id in ids.values():
        refresh_equipment_alerts(equipment_id)
    audit("Sistema", None, "Carga demonstrativa",
          details="Dados fictícios: uma lacuna de registro, um desvio de limite e uma tendência.")
