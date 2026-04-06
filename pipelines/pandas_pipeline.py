import os
import pandas as pd
import psycopg2

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    results_path = os.path.join(base_dir, "results/pandas_results.csv")
    
    if os.path.exists(results_path):
        os.remove(results_path)

    # Step 1: Load users from CSV
    users = pd.read_csv(os.path.join(base_dir, "data/raw/users.csv"))

    # Step 2: Load orders from PostgreSQL
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        dbname="postgres",
        user="postgres",
        password="secret"
    )
    orders = pd.read_sql_query("SELECT * FROM orders", conn)
    conn.close()

    # Step 3: Load events from Parquet
    events = pd.read_parquet(os.path.join(base_dir, "data/parquet/events.parquet"))

    # Step 4: Perform joins (Using explicit suffixes for safety)
    users_orders = users.merge(orders, left_on="id", right_on="user_id", suffixes=("_user", "_order"))
    users_events = users.merge(events, left_on="id", right_on="user_id", suffixes=("_user", "_event"))

    # Step 5: Aggregate per country
    orders_agg = users_orders.groupby("country").agg(
        total_orders=("id_order", "count"),
        avg_order_amount=("amount", "mean")
    ).reset_index()

    events_agg = users_events.groupby("country").agg(
        total_events=("id_event", "count")
    ).reset_index()

    # Step 6: Combine results
    result = orders_agg.merge(events_agg, on="country")
    result = result[["country", "total_orders", "avg_order_amount", "total_events"]]

    # Output
    result.to_csv(results_path, index=False)

if __name__ == "__main__":
    main()