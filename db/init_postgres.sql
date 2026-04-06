-- Auto-generated SQL for loading federated benchmark data

DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS users;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    country VARCHAR(2),
    signup_date TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    amount DECIMAL(10,2),
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    event_type VARCHAR(50),
    timestamp TIMESTAMP
);

copy users from '/tmp/data/raw/users.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');
copy orders from '/tmp/data/raw/orders.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');
copy events from '/tmp/data/raw/events.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',');
