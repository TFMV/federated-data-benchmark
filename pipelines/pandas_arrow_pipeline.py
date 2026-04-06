import os
import pandas as pd
import psycopg2

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    results_path = os.path.join(base_dir, "results/pandas_arrow_results.csv")
    
    if os.path.exists(results_path):
        os.remove(results_path)

    # Step 1: Load users natively into Arrow memory
    # Using engine="pyarrow" makes the actual parsing multithreaded and Arrow-native.
    users = pd.read_csv(
        os.path.join(base_dir, "data/raw/users.csv"),
        engine="pyarrow",
        dtype_backend="pyarrow"
    )

    # Step 2: Load orders natively into Arrow memory
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        dbname="postgres",
        user="postgres",
        password="secret"
    )
    
    # Passing dtype_backend here forces pandas to construct Arrow arrays straight from the DB fetch.
    orders = pd.read_sql_query(
        "SELECT * FROM orders", 
        conn, 
        dtype_backend="pyarrow"
    )
    conn.close()

    # Step 3: Load events natively into Arrow memory
    events = pd.read_parquet(
        os.path.join(base_dir, "data/parquet/events.parquet"),
        engine="pyarrow",
        dtype_backend="pyarrow"
    )

    # Step 4: Perform joins (PyArrow compute functions handle this under the hood)
    users_orders = users.merge(orders, left_on="id", right_on="user_id")
    users_events = users.merge(events, left_on="id", right_on="user_id")

    # Step 5: Aggregate per country
    orders_agg = users_orders.groupby("country").agg(
        total_orders=("id_y", "count"),
        avg_order_amount=("amount", "mean")
    ).reset_index()

    events_agg = users_events.groupby("country").agg(
        total_events=("id_y", "count")
    ).reset_index()

    # Step 6: Combine results
    result = orders_agg.merge(events_agg, on="country")
    result = result[["country", "total_orders", "avg_order_amount", "total_events"]]

    # Output
    result.to_csv(results_path, index=False)

if __name__ == "__main__":
    main()