from datetime import date, timedelta

import database.db as db
from services.alert_service import refresh_equipment_alerts


def test_alert_generation_is_tracked_in_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test_temperature.db")
    db.init_db()

    with db.connect() as conn:
        cursor = conn.execute(
            """INSERT INTO equipment(code,name,category,location,min_low,min_high,
               max_low,max_high,schedule_days,active)
               VALUES(?,?,?,?,?,?,?,?,?,1)""",
            ("TEST-01", "Equipamento de teste", "Geladeira", "Laboratório fictício",
             -5.0, 0.0, 0.0, 7.0, "0,1,2,3,4,5,6"),
        )
        equipment_id = cursor.lastrowid
        samples = [5.0, 5.5, 6.0, 6.5, 7.0, 5.5, 8.5]
        start = date(2026, 12, 1)
        for index, maximum in enumerate(samples):
            conn.execute(
                """INSERT INTO measurements(equipment_id,measurement_date,
                   measurement_time,min_temp,max_temp,notes)
                   VALUES(?,?,?,?,?,?)""",
                (equipment_id, (start + timedelta(days=index)).isoformat(),
                 "08:00", -2.0, maximum, "Fixture fictícia"),
            )
        conn.commit()

    refresh_equipment_alerts(equipment_id)

    alerts = db.rows(
        "SELECT kind,variable FROM alerts WHERE equipment_id=? ORDER BY kind",
        (equipment_id,),
    )
    audit_events = db.rows(
        "SELECT action FROM audit_log WHERE entity='Alerta'"
    )

    assert {(item["kind"], item["variable"]) for item in alerts} == {
        ("Limite", "max_temp"),
        ("Tendência", "max_temp"),
    }
    assert len(audit_events) == 2
    assert all(item["action"] == "Geração automática" for item in audit_events)
