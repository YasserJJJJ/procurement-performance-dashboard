"""Interactive procurement performance report."""

from pathlib import Path

import pandas as pd
import streamlit as st

from analytics import AS_OF, enrich_orders, exceptions, filter_orders, kpis, load_orders, monthly_summary, supplier_summary

st.set_page_config(page_title="Procurement Performance", page_icon="📊", layout="wide")


@st.cache_data
def get_data():
    return enrich_orders(load_orders(Path(__file__).parent / "data" / "purchase_orders.csv"))


def money(value):
    return f"${value:,.0f}"


def percent(value):
    return "N/A" if value is None else f"{value:.1f}%"


data = get_data()

st.title("Procurement Performance Dashboard")
st.caption("Operations analytics · Purchase-order performance · CAD")
st.info(f"Demonstration data only: fictional suppliers and purchase orders. Snapshot as of {AS_OF.date()}.")

st.sidebar.header("Report filters")
suppliers = sorted(data["supplier"].unique())
categories = sorted(data["category"].unique())
chosen_suppliers = st.sidebar.multiselect("Suppliers", suppliers, default=suppliers)
chosen_categories = st.sidebar.multiselect("Categories", categories, default=categories)
min_date, max_date = data["order_date"].min().date(), data["order_date"].max().date()
date_range = st.sidebar.date_input("Order date range", value=(min_date, max_date),
                                   min_value=min_date, max_value=max_date)
st.sidebar.caption("All KPI and charts reflect the selected purchase orders.")

if len(date_range) != 2:
    st.warning("Select both dates to complete the report range.")
    st.stop()

filtered = filter_orders(data, chosen_suppliers, chosen_categories, *date_range)
if filtered.empty:
    st.warning("No purchase orders match the selected filters.")
    st.stop()

m = kpis(filtered)
st.caption(f"{m['orders']} purchase orders | {m['delivered']} delivered")

cards = st.columns(4)
cards[0].metric("Committed spend", money(m["committed"]), help="Sum of purchase order values, including open orders.")
cards[1].metric("Budget variance", money(m["variance"]),
                delta=percent(m["variance_pct"]), delta_color="inverse",
                help="Committed spend minus approved budget. Positive means over budget.")
cards[2].metric("On-time delivery", percent(m["on_time_pct"]),
                help="Delivered on or before due date / all delivered orders. Open orders excluded.")
cards[3].metric("Open overdue", m["open_overdue"], help="Open orders past their expected delivery date.")

st.divider()
st.subheader("Spend and budget")
left, right = st.columns(2)
summary = supplier_summary(filtered)
with left:
    st.markdown("**Monthly spend vs. budget**")
    st.bar_chart(monthly_summary(filtered), color=["#2563eb", "#94a3b8"], width="stretch")
with right:
    st.markdown("**Committed spend by supplier**")
    st.bar_chart(summary[["Committed"]], horizontal=True, color="#2563eb", width="stretch")

st.subheader("Supplier scorecard")
st.caption("On-time rate excludes open orders; N/A indicates that the supplier has no deliveries in the selected period.")
st.dataframe(summary[["Orders", "Committed", "Budget", "Variance", "Delivered", "On-time %", "Overdue"]],
             column_config={
                 "Committed": st.column_config.NumberColumn("Committed (CAD)", format="dollar"),
                 "Budget": st.column_config.NumberColumn("Budget (CAD)", format="dollar"),
                 "Variance": st.column_config.NumberColumn("Variance (CAD)", format="dollar"),
                 "On-time %": st.column_config.NumberColumn(format="%.1f"),
                 "Overdue": st.column_config.NumberColumn("Open overdue"),
             }, width="stretch")

st.subheader("Operational follow-up")
flagged = exceptions(filtered)
st.caption(f"{len(flagged)} orders need review: budget overrun, late delivery or open overdue. Each order appears once.")
if flagged.empty:
    st.success("No exceptions in this selection.")
else:
    st.dataframe(flagged, hide_index=True, width="stretch",
                 column_config={
                     "po_id": "PO ID", "supplier": "Supplier", "category": "Category",
                     "status": "Delivery status", "expected_date": st.column_config.DateColumn("Due date"),
                     "delivery_date": st.column_config.DateColumn("Delivered date"),
                     "days_late": "Days late", "budget_cad": st.column_config.NumberColumn("Budget (CAD)", format="dollar"),
                     "order_value_cad": st.column_config.NumberColumn("Committed (CAD)", format="dollar"),
                     "variance_cad": st.column_config.NumberColumn("Variance (CAD)", format="dollar"),
                 })
st.download_button("Download exception report (CSV)", data=flagged.to_csv(index=False),
                   file_name="procurement_exceptions.csv", mime="text/csv")

with st.expander("How the metrics are calculated"):
    st.markdown("""
- **Committed spend:** sum of purchase order values (not necessarily amounts paid).
- **Budget variance:** committed spend − approved budget.
- **On-time delivery:** on-time delivered orders ÷ all delivered orders.
- **Open overdue:** open orders whose due date is before the snapshot date.
- **Exceptions:** one row per order that is over budget, delivered late or open overdue.
""")
