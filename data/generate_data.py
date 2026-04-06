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
EVENT_TYPES = ["click", "view", "purchase", "signup", "logout", "add_to_cart"]


def load_config():
    config_path = os.path.join(DATA_DIR, "seed_config.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def generate_users(config, rng):
    n = config["counts"]["users"]
    start_date = datetime(2020, 1, 1)
    days = rng.integers(0, 1460, n)
    dates = [start_date + timedelta(days=int(d)) for d in days]
    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "country": rng.choice(COUNTRIES, n),
        "signup_date": dates
    })


def generate_orders(config, rng):
    n = config["counts"]["orders"]
    user_ids = config["counts"]["users"]
    start_date = datetime(2020, 1, 1)
    days = rng.integers(0, 1460, n)
    hours = rng.integers(0, 24, n)
    dates = [start_date + timedelta(days=int(d), hours=int(h)) for d, h in zip(days, hours)]
    amounts = rng.uniform(5.0, 500.0, n)
    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "user_id": rng.integers(1, user_ids + 1, n),
        "amount": amounts,
        "created_at": dates
    })


def generate_events(config, rng):
    n = config["counts"]["events"]
    user_ids = config["counts"]["users"]
    start_date = datetime(2020, 1, 1)
    days = rng.integers(0, 1460, n)
    hours = rng.integers(0, 24, n)
    minutes = rng.integers(0, 60, n)
    timestamps = [start_date + timedelta(days=int(d), hours=int(h), minutes=int(m)) for d, h, m in zip(days, hours, minutes)]
    return pd.DataFrame({
        "id": np.arange(1, n + 1),
        "user_id": rng.integers(1, user_ids + 1, n),
        "event_type": rng.choice(EVENT_TYPES, n),
        "timestamp": timestamps
    })


def ensure_referential_integrity(users_df, orders_df, events_df):
    valid_user_ids = set(users_df["id"])
    orders_df = orders_df[orders_df["user_id"].isin(valid_user_ids)].copy()
    events_df = events_df[events_df["user_id"].isin(valid_user_ids)].copy()
    return orders_df, events_df


def write_csv(df, name):
    path = os.path.join(RAW_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    return path


def write_parquet(df, name):
    path = os.path.join(PARQUET_DIR, f"{name}.parquet")
    df.to_parquet(path, index=False)
    return path


def generate_sql(users_df, orders_df, events_df):
    sql_path = os.path.join(DB_DIR, "init_postgres.sql")
    with open(sql_path, "w") as f:
        f.write("-- Auto-generated SQL for loading federated benchmark data\n\n")
        f.write("DROP TABLE IF EXISTS events;\n")
        f.write("DROP TABLE IF EXISTS orders;\n")
        f.write("DROP TABLE IF EXISTS users;\n\n")
        f.write("CREATE TABLE IF NOT EXISTS users (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    country VARCHAR(2),\n")
        f.write("    signup_date TIMESTAMP\n")
        f.write(");\n\n")
        f.write("CREATE TABLE IF NOT EXISTS orders (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    user_id INTEGER REFERENCES users(id),\n")
        f.write("    amount DECIMAL(10,2),\n")
        f.write("    created_at TIMESTAMP\n")
        f.write(");\n\n")
        f.write("CREATE TABLE IF NOT EXISTS events (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    user_id INTEGER REFERENCES users(id),\n")
        f.write("    event_type VARCHAR(50),\n")
        f.write("    timestamp TIMESTAMP\n")
        f.write(");\n\n")
        f.write("copy users from '/tmp/data/raw/users.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');\n")
        f.write("copy orders from '/tmp/data/raw/orders.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');\n")
        f.write("copy events from '/tmp/data/raw/events.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');\n")
    return sql_path


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PARQUET_DIR, exist_ok=True)

    config = load_config()
    seed = config["seed"]
    rng = np.random.default_rng(seed)

    print("Generating users...")
    users_df = generate_users(config, rng)
    print(f"  Created {len(users_df)} users")

    print("Generating orders...")
    orders_df = generate_orders(config, rng)
    print(f"  Created {len(orders_df)} orders")

    print("Generating events...")
    events_df = generate_events(config, rng)
    print(f"  Created {len(events_df)} events")

    print("Ensuring referential integrity...")
    orders_df, events_df = ensure_referential_integrity(users_df, orders_df, events_df)

    print("Writing CSV files...")
    write_csv(users_df, "users")
    write_csv(orders_df, "orders")
    write_csv(events_df, "events")

    print("Writing Parquet files...")
    write_parquet(users_df, "users")
    write_parquet(orders_df, "orders")
    write_parquet(events_df, "events")

    print("Generating SQL...")
    generate_sql(users_df, orders_df, events_df)

    print("Done.")


if __name__ == "__main__":
    main()