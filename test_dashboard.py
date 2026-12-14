import unittest
from io import StringIO
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from analytics import enrich_orders, exceptions, filter_orders, kpis, load_orders, monthly_summary, supplier_summary

ROOT = Path(__file__).parent
HEADER = "po_id,supplier,category,order_date,expected_date,delivery_date,budget_cad,order_value_cad\n"
ROWS = (
    "P1,A,Equipment,2026-07-01,2026-07-10,2026-07-10,100,110\n"  # on time, over budget
    "P2,A,Equipment,2026-07-01,2026-07-10,2026-07-12,100,90\n"   # late
    "P3,B,Transport,2026-07-02,2026-07-10,,200,210\n"           # overdue
    "P4,B,Transport,2026-07-02,2026-07-20,,200,190\n"           # open, on budget
)
AS_OF = pd.Timestamp("2026-07-15")


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.raw = load_orders(StringIO(HEADER + ROWS))
        self.df = enrich_orders(self.raw, AS_OF)

    def test_spend_and_budget_variance(self):
        m = kpis(self.df)
        self.assertEqual(m["committed"], 600)
        self.assertEqual(m["budget"], 600)
        self.assertEqual(m["variance_pct"], 0)
        self.assertEqual(m["over_budget"], 2)

    def test_on_time_excludes_undelivered_orders(self):
        m = kpis(self.df)
        self.assertEqual(m["delivered"], 2)
        self.assertEqual(m["on_time_pct"], 50)

    def test_overdue_and_boundary(self):
        self.assertEqual(kpis(self.df)["open_overdue"], 1)
        self.assertEqual(self.df["status"].tolist(),
                         ["Delivered on time", "Delivered late", "Open overdue", "Open"])
        self.assertEqual(self.df["days_late"].tolist(), [0, 2, 5, 0])
        edge = enrich_orders(self.raw, pd.Timestamp("2026-07-10"))
        self.assertFalse(edge.loc[edge.po_id == "P3", "overdue_open"].item())

    def test_future_delivery_is_open_at_snapshot(self):
        historical = enrich_orders(self.raw, pd.Timestamp("2026-07-11"))
        self.assertEqual(historical.loc[historical.po_id == "P2", "status"].item(), "Open overdue")

    def test_supplier_summary(self):
        s = supplier_summary(self.df)
        self.assertEqual(s.loc["A", "On-time %"], 50)
        self.assertTrue(pd.isna(s.loc["B", "On-time %"]))
        self.assertEqual(s.loc["B", "Committed"], 400)

    def test_monthly_sum(self):
        s = monthly_summary(self.df)
        self.assertEqual(s.loc["2026-07", "Committed"], 600)

    def test_filter_by_supplier_category_and_dates(self):
        selection = filter_orders(self.df, ["B"], ["Transport"], "2026-07-02", "2026-07-02")
        self.assertEqual(selection["po_id"].tolist(), ["P3", "P4"])
        self.assertIsNone(kpis(selection)["on_time_pct"])

    def test_empty_selection(self):
        selection = filter_orders(self.df, [], ["Equipment"], "2026-07-01", "2026-07-31")
        self.assertEqual(kpis(selection)["orders"], 0)
        self.assertIsNone(kpis(selection)["variance_pct"])
        self.assertIsNone(kpis(selection)["on_time_pct"])

    def test_exceptions_unique(self):
        self.assertEqual(set(exceptions(self.df)["po_id"]), {"P1", "P2", "P3"})
        self.assertTrue(exceptions(self.df)["po_id"].is_unique)

    def test_duplicate_ids_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            load_orders(StringIO(HEADER + ROWS + ROWS))

    def test_invalid_date_and_amount_rejected(self):
        for row in [
            "P5,A,Equipment,2026-07-01,2026-06-30,,100,99\n",
            "P5,A,Equipment,2026-07-01,2026-07-10,,100,-99\n",
            "P5,A,Equipment,2026-07-01,2026-07-10,,0,99\n",
        ]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                load_orders(StringIO(HEADER + row))

    def test_demo_dataset(self):
        sample = load_orders(ROOT / "data" / "purchase_orders.csv")
        self.assertEqual(len(sample), 120)
        self.assertEqual(sample["supplier"].nunique(), 6)


class DashboardTests(unittest.TestCase):
    def test_app_renders_and_filters(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
        self.assertFalse(app.exception, str(app.exception))
        self.assertEqual(len(app.metric), 4)
        self.assertEqual(app.metric[0].label, "Committed spend")
        app.sidebar.multiselect[0].set_value(["Atlas Industrial"]).run(timeout=30)
        self.assertFalse(app.exception, str(app.exception))
        expected = kpis(enrich_orders(load_orders(ROOT / "data" / "purchase_orders.csv")).query("supplier == 'Atlas Industrial'"))
        self.assertEqual(app.metric[0].value, f"${expected['committed']:,.0f}")

    def test_empty_filter_warns_instead_of_crashing(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
        app.sidebar.multiselect[0].set_value([]).run(timeout=30)
        self.assertFalse(app.exception, str(app.exception))
        self.assertTrue(any("No purchase orders" in entry.value for entry in app.warning))


if __name__ == "__main__":
    unittest.main()
