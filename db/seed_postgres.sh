#!/bin/bash
docker exec some-postgres mkdir -p /tmp/data/raw
docker cp db/init_postgres.sql some-postgres:/tmp/init_postgres.sql
docker cp data/raw/users.csv some-postgres:/tmp/data/raw/
docker cp data/raw/orders.csv some-postgres:/tmp/data/raw/
docker cp data/raw/events.csv some-postgres:/tmp/data/raw/
docker exec -i some-postgres bash -c "PGPASSWORD=secret psql -h localhost -U postgres -d postgres -f /tmp/init_postgres.sql"