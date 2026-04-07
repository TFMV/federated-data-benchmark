import os
import yaml
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PARQUET_DIR = os.path.join(DATA_DIR, "parquet")
DB_DIR = os.path.join(BASE_DIR, "db")

COUNTRIES = ["US", "CA", "UK", "DE", "FR", "JP", "AU", "BR", "IN", "MX"]
PLANS = ["free", "pro", "enterprise"]

EVENT_TYPES = ["click", "view", "purchase", "signup", "logout", "add_to_cart"]
DEVICES = ["mobile", "desktop", "tablet"]
OSES = ["ios", "android", "windows", "mac"]
BROWSERS = ["chrome", "safari", "firefox"]

ORDER_STATUS = ["completed", "refunded", "pending"]
PAYMENT_METHODS = ["card", "paypal", "crypto"]

PAGES = ["home", "product", "checkout", "search", "profile", "landing"]
REFERRERS = ["google", "twitter", "facebook", "direct", "email", None]


def load_config():
    config_path = os.path.join(DATA_DIR, "seed_config.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


# ------------------------
# USERS
# ------------------------

def generate_users(config, rng):
    n = config["counts"]["users"]

    start_date = datetime(2020, 1, 1)
    days = rng.integers(0, 1460, n)
    signup_dates = pd.to_datetime(start_date) + pd.to_timedelta(days, unit="D")

    ages = pd.Series(rng.integers(18, 75, n), dtype="Int64")
    mask = rng.random(n) < 0.15
    ages[mask] = pd.NA

    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "country": rng.choice(COUNTRIES, n),
        "signup_date": signup_dates,
        "plan": rng.choice(PLANS, n, p=[0.7, 0.25, 0.05]),
        "age": ages
    })


# ------------------------
# ORDERS
# ------------------------

def generate_orders(config, rng):
    n = config["counts"]["orders"]
    user_ids = config["counts"]["users"]

    start_date = datetime(2020, 1, 1)
    days = rng.integers(0, 1460, n)
    hours = rng.integers(0, 24, n)

    created_at = (
        pd.to_datetime(start_date)
        + pd.to_timedelta(days, unit="D")
        + pd.to_timedelta(hours, unit="h")
    )

    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "user_id": rng.integers(1, user_ids + 1, n),
        "amount": rng.uniform(5.0, 500.0, n).round(2),
        "created_at": created_at,
        "status": rng.choice(ORDER_STATUS, n, p=[0.85, 0.05, 0.10]),
        "payment_method": rng.choice(PAYMENT_METHODS, n)
    })


# ------------------------
# EVENTS (heavy / columnar)
# ------------------------

def generate_events(config, rng):
    n = config["counts"]["events"]
    user_ids = config["counts"]["users"]

    start_date = datetime(2020, 1, 1)

    days = rng.integers(0, 1460, n)
    hours = rng.integers(0, 24, n)
    minutes = rng.integers(0, 60, n)

    timestamps = (
        pd.to_datetime(start_date)
        + pd.to_timedelta(days, unit="D")
        + pd.to_timedelta(hours, unit="h")
        + pd.to_timedelta(minutes, unit="m")
    )

    # Session modeling: multiple events per session
    session_ids = rng.integers(1, n // 5 + 1, n).astype(str)

    duration_ms = rng.integers(100, 30000, n)

    scroll_depth = rng.random(n) * 100
    # introduce nulls (~20%)
    mask = rng.random(n) < 0.2
    scroll_depth[mask] = np.nan

    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "user_id": rng.integers(1, user_ids + 1, n),
        "event_type": rng.choice(EVENT_TYPES, n),
        "timestamp": timestamps,

        # wide columns
        "device": rng.choice(DEVICES, n),
        "os": rng.choice(OSES, n),
        "browser": rng.choice(BROWSERS, n),

        "session_id": session_ids,
        "duration_ms": duration_ms,

        "page": rng.choice(PAGES + [None], n),
        "referrer": rng.choice(REFERRERS, n),

        "scroll_depth": scroll_depth,
        "interaction_count": rng.integers(1, 20, n)
    })


# ------------------------
# INTEGRITY
# ------------------------

def ensure_referential_integrity(users_df, orders_df, events_df):
    valid_user_ids = set(users_df["id"])

    orders_df = orders_df[orders_df["user_id"].isin(valid_user_ids)].copy()
    events_df = events_df[events_df["user_id"].isin(valid_user_ids)].copy()

    return orders_df, events_df


# ------------------------
# WRITERS
# ------------------------

def write_csv(df, name):
    path = os.path.join(RAW_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    return path


def write_parquet(df, name):
    path = os.path.join(PARQUET_DIR, f"{name}.parquet")
    df.to_parquet(path, index=False)
    return path


# ------------------------
# SQL GENERATION
# ------------------------

def generate_sql(users_df, orders_df, events_df):
    sql_path = os.path.join(DB_DIR, "init_postgres.sql")

    with open(sql_path, "w") as f:
        f.write("-- Auto-generated SQL for federated benchmark\n\n")

        f.write("DROP TABLE IF EXISTS events;\n")
        f.write("DROP TABLE IF EXISTS orders;\n")
        f.write("DROP TABLE IF EXISTS users;\n\n")

        f.write("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    country VARCHAR(2),
    signup_date TIMESTAMP,
    plan VARCHAR(20),
    age INTEGER
);
""")

        f.write("""
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    amount DECIMAL(10,2),
    created_at TIMESTAMP,
    status VARCHAR(20),
    payment_method VARCHAR(20)
);
""")

        f.write("""
CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    event_type VARCHAR(50),
    timestamp TIMESTAMP,
    device VARCHAR(20),
    os VARCHAR(20),
    browser VARCHAR(20),
    session_id VARCHAR(50),
    duration_ms INTEGER,
    page VARCHAR(50),
    referrer VARCHAR(50),
    scroll_depth DOUBLE PRECISION,
    interaction_count INTEGER
);
""")

        f.write("""
copy users from '/tmp/data/raw/users.csv' WITH (FORMAT csv, HEADER true);
copy orders from '/tmp/data/raw/orders.csv' WITH (FORMAT csv, HEADER true);
copy events from '/tmp/data/raw/events.csv' WITH (FORMAT csv, HEADER true);
""")

    return sql_path


# ------------------------
# MAIN
# ------------------------

def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PARQUET_DIR, exist_ok=True)

    config = load_config()
    seed = config["seed"]
    rng = np.random.default_rng(seed)

    print("Generating users...")
    users_df = generate_users(config, rng)
    print(f"  {len(users_df):,} users")

    print("Generating orders...")
    orders_df = generate_orders(config, rng)
    print(f"  {len(orders_df):,} orders")

    print("Generating events...")
    events_df = generate_events(config, rng)
    print(f"  {len(events_df):,} events")

    print("Ensuring referential integrity...")
    orders_df, events_df = ensure_referential_integrity(users_df, orders_df, events_df)

    print("Writing CSV...")
    write_csv(users_df, "users")
    write_csv(orders_df, "orders")
    write_csv(events_df, "events")

    print("Writing Parquet...")
    write_parquet(users_df, "users")
    write_parquet(orders_df, "orders")
    write_parquet(events_df, "events")

    print("Generating SQL...")
    generate_sql(users_df, orders_df, events_df)

    print("Done.")


if __name__ == "__main__":
    main()
