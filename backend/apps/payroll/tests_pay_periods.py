from datetime import date, timedelta

from django.test import SimpleTestCase

from apps.payroll.services_pay_periods import employee_pay_period, worker_pay_period


class EmployeePayPeriodTests(SimpleTestCase):
    def test_owner_examples(self):
        self.assertEqual(employee_pay_period(2026, 12), (date(2026, 11, 20), date(2026, 12, 20)))   # 31 days
        self.assertEqual(employee_pay_period(2027, 1), (date(2026, 12, 21), date(2027, 1, 20)))
        self.assertEqual(employee_pay_period(2027, 2), (date(2027, 1, 21), date(2027, 2, 17)))      # 28 days
        self.assertEqual(employee_pay_period(2028, 2), (date(2028, 1, 21), date(2028, 2, 18)))      # leap year, 29 days

    def test_periods_are_back_to_back_and_month_long(self):
        previous_end = None
        for year in (2026, 2027, 2028):
            for month in range(1, 13):
                start, end = employee_pay_period(year, month)
                self.assertEqual((end - start).days + 1, (date(year + month // 12, month % 12 + 1, 1) - date(year, month, 1)).days)
                if previous_end is not None:
                    self.assertEqual(start, previous_end + timedelta(days=1))   # no gap, no overlap
                previous_end = end


class WorkerPayPeriodTests(SimpleTestCase):
    def test_run_on_the_tenth_pays_the_previous_month(self):
        self.assertEqual(worker_pay_period(date(2027, 1, 10)), (date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(worker_pay_period(date(2028, 3, 10)), (date(2028, 2, 1), date(2028, 2, 29)))
