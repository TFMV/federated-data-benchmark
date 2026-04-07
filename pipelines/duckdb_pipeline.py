import os
import duckdb


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    results_path = os.path.join(base_dir, "results/duckdb_results.csv")

    if os.path.exists(results_path):
        os.remove(results_path)

    users_csv = os.path.join(base_dir, "data/raw/users.csv")
    events_parquet = os.path.join(base_dir, "data/parquet/events.parquet")

    conn = duckdb.connect(database=":memory:")

    conn.execute("INSTALL postgres")
    conn.execute("LOAD postgres")
    conn.execute(
        "ATTACH 'host=localhost port=5432 dbname=postgres user=postgres password=secret' AS pg (TYPE POSTGRES)"
    )

    query = f"""
    WITH users AS (
        SELECT * FROM read_csv_auto('{users_csv}')
    ),

    -- ------------------------
    -- STEP 1: EVENT PREPROCESSING (mirror pandas/arrow pipeline)
    -- ------------------------
    filtered_events AS (
        SELECT
            id,
            user_id,
            event_type,
            timestamp,
            device,
            os,
            browser,
            session_id,
            duration_ms,
            interaction_count,

            CASE WHEN device = 'mobile' THEN 1 ELSE 0 END AS is_mobile,
            CASE WHEN interaction_count > 5 THEN 1 ELSE 0 END AS is_engaged
        FROM read_parquet('{events_parquet}')
        WHERE event_type IN ('click', 'view', 'add_to_cart')
          AND duration_ms > 200
    ),

    session_agg AS (
        SELECT
            user_id,
            session_id,
            SUM(duration_ms) AS session_duration,
            COUNT(*) AS session_events,
            SUM(is_engaged) AS engaged_events,
            SUM(is_mobile) AS mobile_events
        FROM filtered_events
        GROUP BY user_id, session_id
    ),

    user_event_features AS (
        SELECT
            user_id,
            AVG(session_duration) AS avg_session_duration,
            COUNT(session_id) AS total_sessions,
            SUM(session_events) AS total_events,
            SUM(engaged_events) AS engaged_events,
            SUM(mobile_events) AS mobile_events
        FROM session_agg
        GROUP BY user_id
    ),

    -- ------------------------
    -- STEP 2: ORDER AGGREGATION
    -- ------------------------
    orders_agg AS (
        SELECT
            user_id,
            COUNT(id) AS total_orders,
            AVG(amount) AS avg_order_amount
        FROM pg.orders
        GROUP BY user_id
    ),

    -- ------------------------
    -- STEP 3: USER ENRICHMENT (join stage)
    -- ------------------------
    user_enriched AS (
        SELECT
            u.id,
            u.country,

            COALESCE(ue.total_events, 0) AS total_events,
            COALESCE(ue.total_sessions, 0) AS total_sessions,
            COALESCE(ue.engaged_events, 0) AS engaged_events,

            COALESCE(o.total_orders, 0) AS total_orders,
            COALESCE(o.avg_order_amount, 0) AS avg_order_amount
        FROM users u
        LEFT JOIN user_event_features ue ON u.id = ue.user_id
        LEFT JOIN orders_agg o ON u.id = o.user_id
    )

    -- ------------------------
    -- STEP 4: FINAL AGGREGATION
    -- ------------------------
    SELECT
        country,
        SUM(total_orders) AS total_orders,
        AVG(avg_order_amount) AS avg_order_amount,
        SUM(total_events) AS total_events
    FROM user_enriched
    GROUP BY country
    ORDER BY country
    """

    conn.sql(query).to_csv(results_path, header=True)

    conn.close()


if __name__ == "__main__":
    main()
