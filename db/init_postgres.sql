-- Auto-generated SQL for federated benchmark

DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS users;


CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    country VARCHAR(2),
    signup_date TIMESTAMP,
    plan VARCHAR(20),
    age INTEGER
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    amount DECIMAL(10,2),
    created_at TIMESTAMP,
    status VARCHAR(20),
    payment_method VARCHAR(20)
);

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

copy users from '/tmp/data/raw/users.csv' WITH (FORMAT csv, HEADER true);
copy orders from '/tmp/data/raw/orders.csv' WITH (FORMAT csv, HEADER true);
copy events from '/tmp/data/raw/events.csv' WITH (FORMAT csv, HEADER true);
