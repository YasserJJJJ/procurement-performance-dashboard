"""Generate a reproducible, fictional purchase-order dataset."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SUPPLIERS = {
    "Atlas Industrial": ("Equipment", 2200),
    "Cedar Safety": ("Safety supplies", 650),
    "Northline Logistics": ("Transport", 3200),
    "Maple Components": ("Equipment", 1500),
    "Harbour Office": ("Office supplies", 380),
    "Summit Transport": ("Transport", 2800),
}
AS_OF = date(2026, 7, 15)


def generate(path: Path, n: int = 120, seed: int = 42) -> None:
    rng = random.Random(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["po_id", "supplier", "category", "order_date",
                         "expected_date", "delivery_date", "budget_cad", "order_value_cad"])
        for i in range(n):
            supplier = rng.choice(list(SUPPLIERS))
            category, avg = SUPPLIERS[supplier]
            ordered = date(2026, 1, 1) + timedelta(days=rng.randrange(181))
            expected = ordered + timedelta(days=rng.randint(7, 25))
            delay = rng.choice([-3, -2, -1, 0, 0, 0, 1, 3, 7, 12])
            if supplier == "Summit Transport":
                delay += 3
            actual = expected + timedelta(days=delay)
            # A blank delivery date means still open at the report date.
            delivery = "" if actual > AS_OF or rng.random() < 0.07 else actual.isoformat()
            budget = max(100, round(avg * rng.uniform(0.6, 1.5) / 10) * 10)
            value = round(budget * rng.uniform(0.90, 1.19))
            writer.writerow([f"PO-{i + 1:04d}", supplier, category,
                             ordered.isoformat(), expected.isoformat(), delivery, budget, value])


if __name__ == "__main__":
    generate(Path(__file__).parent / "data" / "purchase_orders.csv")
