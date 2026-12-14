# Procurement Performance Dashboard

A small Streamlit dashboard for analyzing purchasing performance. It answers three practical business questions:

1. Are purchase orders within their approved budget?
2. Which suppliers deliver on time?
3. Which orders require follow-up?

**Stack:** Python, pandas, Streamlit, CSV, unittest, GitHub Actions.

## Run on macOS (or Linux)

Python 3.11 or 3.12 recommended. No database, Power BI installation or cloud account is required.

```bash
git clone https://github.com/YasserJJJJ/procurement-performance-dashboard.git
cd procurement-performance-dashboard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit opens the dashboard in your browser at http://localhost:8501.

## Dashboard

- Filter by supplier, purchase category and date range.
- Monitor committed spend, budget variance, on-time delivery and open overdue orders.
- Compare monthly committed spend against budget; view spend and delivery performance by supplier.
- Review exceptions and download the filtered follow-up list as CSV.

The included dataset contains **120 fictional purchase orders, six suppliers and four categories**. Dates cover January–June 2026 with a fixed July 15 reporting snapshot.

### Sample results — fictional data

| KPI | All orders |
| --- | ---: |
| Purchase orders | 120 |
| Committed spend | CAD 247,525 |
| Approved budget | CAD 236,470 |
| Budget variance | +CAD 11,055 (+4.7%) |
| On-time delivery (delivered orders only) | 60.9% |
| Open overdue | 8 |

These are the reproducible results of the synthetic demonstration, not real company performance.

## KPI definitions

| KPI | Calculation |
| --- | --- |
| Committed spend | Sum of purchase-order values, including undelivered orders; not necessarily invoices paid |
| Budget variance | Committed spend minus approved budget |
| On-time delivery rate | Orders delivered by their due date / all delivered orders; N/A if none have been delivered |
| Open overdue | Undelivered orders whose expected delivery date is before the report snapshot |
| Exception | Order is over budget, delivered late or open overdue; one row per flagged order |

For example, if a supplier delivers eight of ten completed orders by their due date, its on-time rate is 80%. Open orders are not part of the denominator.

## Data and validation

```
CSV → validate IDs, dates and amounts → derive delivery/budget flags
    → filter and aggregate with pandas → Streamlit report → CSV export
```

`data/purchase_orders.csv` contains the reproducible synthetic input. The script `python generate_data.py` regenerates it with a fixed random seed. Loading checks for duplicate IDs, invalid dates and negative or missing amounts. The analytics module keeps business logic separate from the interface.

A blank delivery date means the order is open. A purchase order delivered after the report date is also open at the snapshot.

## Tests

```bash
python -m unittest -v
```

**14 tests passed locally**, including two Streamlit AppTest cases for dashboard rendering, filter updates and empty selections. GitHub Actions is configured to run the suite.

## Files

- `analytics.py` — data validation, filtering, aggregation and KPI formulas.
- `app.py` — Streamlit dashboard.
- `generate_data.py` — deterministic synthetic dataset creation.
- `data/purchase_orders.csv` — example purchase orders.
- `test_dashboard.py` — analytics and UI tests.

## Scope

Educational business reporting demo, not a real purchasing system. The data and supplier identities are fictitious. It uses deterministic business rules, not AI or machine learning. A production version could connect to an ERP system, add invoice/payment reconciliation and schedule report refreshes; those are not implemented here.
