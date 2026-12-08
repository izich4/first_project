import unittest
from datetime import date, timedelta

from utils import parse_date, get_deadline_status


class TestDateUtils(unittest.TestCase):
    def test_parse_valid_date(self):
        self.assertEqual(parse_date("25.12.2026"), date(2026, 12, 25))

    def test_parse_invalid_date(self):
        self.assertIsNone(parse_date("32.13.2026"))
        self.assertIsNone(parse_date("завтра"))

    def test_status_today(self):
        today_str = date.today().strftime("%d.%m.%Y")
        self.assertEqual(get_deadline_status(today_str), "🔴 Сдать СЕГОДНЯ!")

    def test_status_overdue(self):
        yesterday_str = (date.today() - timedelta(days=1)).strftime("%d.%m.%Y")
        self.assertEqual(get_deadline_status(yesterday_str), "⚫ Просрочено на 1 дн.")

    def test_status_urgent_and_safe(self):
        in_two_days = (date.today() + timedelta(days=2)).strftime("%d.%m.%Y")
        in_ten_days = (date.today() + timedelta(days=10)).strftime("%d.%m.%Y")
        self.assertIn("🔴", get_deadline_status(in_two_days))
        self.assertIn("🟢", get_deadline_status(in_ten_days))


if __name__ == "__main__":
    unittest.main()