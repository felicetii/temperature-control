import unittest

from services.temperature_rules import (
    classify_limits,
    has_three_consecutive_rises,
    missing_scheduled_dates,
)


class TemperatureRulesTests(unittest.TestCase):
    def test_classify_limits(self):
        self.assertEqual(classify_limits(0, 1, 5), "Abaixo")
        self.assertEqual(classify_limits(6, 1, 5), "Acima")
        self.assertIsNone(classify_limits(3, 1, 5))

    def test_three_consecutive_rises(self):
        data = [
            {"measurement_date": "2026-12-01", "max_temp": 5.0},
            {"measurement_date": "2026-12-02", "max_temp": 5.5},
            {"measurement_date": "2026-12-03", "max_temp": 6.0},
            {"measurement_date": "2026-12-04", "max_temp": 6.5},
        ]
        self.assertTrue(has_three_consecutive_rises(data, "max_temp", 3))

    def test_equal_value_interrupts_trend(self):
        data = [
            {"measurement_date": "2026-12-01", "max_temp": 5.0},
            {"measurement_date": "2026-12-02", "max_temp": 5.5},
            {"measurement_date": "2026-12-03", "max_temp": 5.5},
            {"measurement_date": "2026-12-04", "max_temp": 6.5},
        ]
        self.assertFalse(has_three_consecutive_rises(data, "max_temp", 3))

    def test_gap_interrupts_trend(self):
        data = [
            {"measurement_date": "2026-12-01", "max_temp": 5.0},
            {"measurement_date": "2026-12-02", "max_temp": 5.5},
            {"measurement_date": "2026-12-04", "max_temp": 6.0},
            {"measurement_date": "2026-12-05", "max_temp": 6.5},
        ]
        self.assertFalse(has_three_consecutive_rises(data, "max_temp", 3))

    def test_missing_scheduled_dates(self):
        equipment = {"schedule_days": "0,1,2,3,4,5,6"}
        missing = missing_scheduled_dates(
            equipment, {"2026-12-07", "2026-12-09"},
            __import__("datetime").date(2026, 12, 7),
            __import__("datetime").date(2026, 12, 9),
        )
        self.assertEqual([item.isoformat() for item in missing], ["2026-12-08"])


if __name__ == "__main__":
    unittest.main()
