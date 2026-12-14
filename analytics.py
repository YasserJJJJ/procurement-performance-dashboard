"""Procurement KPI calculations, kept separate from the Streamlit UI."""

import pandas as pd

AS_OF = pd.Timestamp("2026-07-15")
REQUIRED = {"po_id", "supplier", "category", "order_date",
            "expected_date", "delivery_date", "budget_cad", "order_value_cad"}


def load_orders(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if not REQUIRED.issubset(df.columns):
        raise ValueError("Missing required purchase-order columns")
    for col in ("po_id", "supplier", "category"):
        if df[col].isna().any() or df[col].astype(str).str.strip().eq("").any():
            raise ValueError(f"Missing {col}")
    if df["po_id"].duplicated().any():
        raise ValueError("Duplicate purchase order ID")
    for col in ("order_date", "expected_date", "delivery_date"):
        df[col] = pd.to_datetime(df[col], format="%Y-%m-%d", errors="raise")
    if df[["order_date", "expected_date"]].isna().any().any():
        raise ValueError("Order and expected dates are required")
    if df["expected_date"].lt(df["order_date"]).any():
        raise ValueError("Expected delivery cannot precede order")
    if df["delivery_date"].lt(df["order_date"]).any():
        raise ValueError("Actual delivery cannot precede order")
    for col in ("budget_cad", "order_value_cad"):
        df[col] = pd.to_numeric(df[col], errors="raise")
        if df[col].isna().any() or (~df[col].between(0, 1e9)).any():
            raise ValueError(f"Invalid amount: {col}")
    if df["budget_cad"].le(0).any():
        raise ValueError("Budget must be positive")
    return df


def enrich_orders(df: pd.DataFrame, as_of=AS_OF) -> pd.DataFrame:
    """Return a report snapshot, with delivery and budget flags."""
    as_of = pd.Timestamp(as_of)
    df = df.loc[df["order_date"].le(as_of)].copy()
    delivered = df["delivery_date"].notna() & df["delivery_date"].le(as_of)
    on_time = delivered & df["delivery_date"].le(df["expected_date"])
    overdue = ~delivered & df["expected_date"].lt(as_of)
    df["delivered"] = delivered
    df["on_time"] = on_time
    df["overdue_open"] = overdue
    df["status"] = "Open"
    df.loc[delivered & ~on_time, "status"] = "Delivered late"
    df.loc[on_time, "status"] = "Delivered on time"
    df.loc[overdue, "status"] = "Open overdue"
    end_date = df["delivery_date"].where(delivered, as_of)
    df["days_late"] = (end_date - df["expected_date"]).dt.days.clip(lower=0)
    df["variance_cad"] = df["order_value_cad"] - df["budget_cad"]
    df["over_budget"] = df["variance_cad"].gt(0)
    return df


def filter_orders(df, suppliers, categories, start, end):
    return df.loc[
        df["supplier"].isin(suppliers) & df["category"].isin(categories)
        & df["order_date"].between(pd.Timestamp(start), pd.Timestamp(end))
    ].copy()


def kpis(df: pd.DataFrame) -> dict:
    budget = float(df["budget_cad"].sum())
    spend = float(df["order_value_cad"].sum())
    delivered = int(df["delivered"].sum())
    return {
        "orders": len(df),
        "committed": spend,
        "budget": budget,
        "variance": spend - budget,
        "variance_pct": 100 * (spend - budget) / budget if budget else None,
        "on_time_pct": 100 * df["on_time"].sum() / delivered if delivered else None,
        "delivered": delivered,
        "open_overdue": int(df["overdue_open"].sum()),
        "over_budget": int(df["over_budget"].sum()),
    }


def supplier_summary(df):
    summary = df.groupby("supplier").agg(
        Orders=("po_id", "count"),
        Committed=("order_value_cad", "sum"),
        Budget=("budget_cad", "sum"),
        Delivered=("delivered", "sum"),
        On_time=("on_time", "sum"),
        Overdue=("overdue_open", "sum"),
    )
    summary["Variance"] = summary["Committed"] - summary["Budget"]
    summary["On-time %"] = 100 * summary["On_time"] / summary["Delivered"].where(summary["Delivered"] > 0)
    return summary.sort_values("Committed", ascending=False)


def monthly_summary(df):
    return df.assign(Month=df["order_date"].dt.to_period("M").astype(str)).groupby("Month").agg(
        Committed=("order_value_cad", "sum"), Budget=("budget_cad", "sum")
    )


def exceptions(df):
    flagged = df["over_budget"] | df["overdue_open"] | df["status"].eq("Delivered late")
    return df.loc[flagged, [
        "po_id", "supplier", "category", "status", "expected_date", "delivery_date",
        "days_late", "budget_cad", "order_value_cad", "variance_cad"
    ]].sort_values(["days_late", "variance_cad"], ascending=False)
