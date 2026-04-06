import os
import duckdb

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    results_path = os.path.join(base_dir, "results/duckdb_results.csv")
    
    if os.path.exists(results_path):
        os.remove(results_path)

    users_csv = os.path.join(base_dir, "data/raw/users.csv")
    events_parquet = os.path.join(base_dir, "data/parquet/events.parquet")

    # Connect to in-memory DuckDB
    conn = duckdb.connect(database=":memory:")

    # Load Postgres extension and attach the database directly
    conn.execute("INSTALL postgres")
    conn.execute("LOAD postgres")
    conn.execute("ATTACH 'host=localhost port=5432 dbname=postgres user=postgres password=secret' AS pg (TYPE POSTGRES)")

    # Execute the query using CTEs to avoid the Cartesian fan-out, 
    # and reading directly from the files/postgres to avoid memory materialization.
    query = f"""
        WITH users AS (
            SELECT * FROM read_csv_auto('{users_csv}')
        ),
        orders_agg AS (
            SELECT u.country,
                COUNT(o.id) AS total_orders,
                AVG(o.amount) AS avg_order_amount
            FROM users u
            JOIN pg.orders o ON u.id = o.user_id
            GROUP BY u.country
        ),
        events_agg AS (
            SELECT u.country,
                COUNT(e.id) AS total_events
            FROM users u
            JOIN read_parquet('{events_parquet}') e ON u.id = e.user_id
            GROUP BY u.country
        )
        SELECT 
            o.country,
            o.total_orders,
            o.avg_order_amount,
            e.total_events
        FROM orders_agg o
        JOIN events_agg e ON o.country = e.country
    """

    # conn.sql() returns a relation object, which has a highly optimized native .to_csv() writer
    conn.sql(query).to_csv(results_path, header=True)

    conn.close()

if __name__ == "__main__":
    main()