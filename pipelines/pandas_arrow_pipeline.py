import os
import pandas as pd
import psycopg2


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    results_path = os.path.join(base_dir, "results/pandas_arrow_results.csv")

    if os.path.exists(results_path):
        os.remove(results_path)

    # ------------------------
    # Step 1: Load users (Arrow-backed)
    # ------------------------
    users = pd.read_csv(
        os.path.join(base_dir, "data/raw/users.csv"),
        engine="pyarrow",
        dtype_backend="pyarrow",
        parse_dates=["signup_date"]
    )

    # ------------------------
    # Step 2: Load orders (Arrow-backed)
    # ------------------------
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        dbname="postgres",
        user="postgres",
        password="secret"
    )

    orders = pd.read_sql_query(
        "SELECT * FROM orders",
        conn,
        dtype_backend="pyarrow",
        parse_dates=["created_at"]
    )
    conn.close()

    # ------------------------
    # Step 3: Load events (Arrow-backed)
    # ------------------------
    events = pd.read_parquet(
        os.path.join(base_dir, "data/parquet/events.parquet"),
        engine="pyarrow",
        dtype_backend="pyarrow"
    )

    # ------------------------
    # Step 4: EVENT PREPROCESSING (same as pandas, Arrow-backed)
    # ------------------------

    # Filtering
    events = events[
        (events["event_type"].isin(["click", "view", "add_to_cart"])) &
        (events["duration_ms"] > 200)
    ]

    # Derived columns (Arrow-friendly)
    events["is_mobile"] = (events["device"] == "mobile").astype("int8[pyarrow]")
    events["is_engaged"] = (events["interaction_count"] > 5).astype("int8[pyarrow]")

    # Session-level aggregation
    session_agg = (
        events.groupby(["user_id", "session_id"])
        .agg(
            session_duration=("duration_ms", "sum"),
            session_events=("id", "count"),
            engaged_events=("is_engaged", "sum"),
            mobile_events=("is_mobile", "sum"),
        )
        .reset_index()
    )

    # User-level aggregation
    user_event_features = (
        session_agg.groupby("user_id")
        .agg(
            avg_session_duration=("session_duration", "mean"),
            total_sessions=("session_id", "count"),
            total_events=("session_events", "sum"),
            engaged_events=("engaged_events", "sum"),
            mobile_events=("mobile_events", "sum"),
        )
        .reset_index()
    )

    # ------------------------
    # Step 5: ORDER AGGREGATION
    # ------------------------

    orders_agg = (
        orders.groupby("user_id")
        .agg(
            total_orders=("id", "count"),
            avg_order_amount=("amount", "mean"),
        )
        .reset_index()
    )

    # ------------------------
    # Step 6: JOIN
    # ------------------------

    users_enriched = users.merge(
        user_event_features,
        left_on="id",
        right_on="user_id",
        how="left"
    )

    users_enriched = users_enriched.merge(
        orders_agg,
        left_on="id",
        right_on="user_id",
        how="left"
    )

    # Fill nulls (Arrow-safe)
    users_enriched["total_events"] = users_enriched["total_events"].fillna(0)
    users_enriched["total_orders"] = users_enriched["total_orders"].fillna(0)
    users_enriched["avg_order_amount"] = users_enriched["avg_order_amount"].fillna(0)

    # ------------------------
    # Step 7: FINAL AGGREGATION
    # ------------------------

    result = (
        users_enriched.groupby("country")
        .agg(
            total_orders=("total_orders", "sum"),
            avg_order_amount=("avg_order_amount", "mean"),
            total_events=("total_events", "sum"),
        )
        .reset_index()
    )

    result = result[["country", "total_orders", "avg_order_amount", "total_events"]]

    # ------------------------
    # Output
    # ------------------------

    result.to_csv(results_path, index=False)


if __name__ == "__main__":
    main()
