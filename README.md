# Federated Data Benchmark

A benchmark comparing three data-processing pipelines operating on the same federated dataset split across CSV, PostgreSQL, and Parquet:

- **pandas** — baseline, native dtypes
- **pandas + Arrow** — pandas with `dtype_backend="pyarrow"` at ingestion
- **DuckDB** — SQL-only, zero pandas joins

## Goal: Understand how user behavior (events) and purchasing activity (orders) vary by user segment (country, plan, and lifecycle timing)

---

## Quick Start

```bash
# 1. Create & activate venv
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start Postgres
docker run -d --name some-postgres -e POSTGRES_PASSWORD=secret -p 5432:5432 postgres:latest

# 4. Generate data
python data/generate_data.py

# 5. Seed Postgres
bash db/seed_postgres.sh

# 6. Run all benchmarks
python benchmark/run_bench.py
```

---

## Prerequisites

| Tool | Purpose |
|------|---------|
| Python 3.11+ | Runtime |
| Docker | Postgres container |
| macOS / Linux | Supported platforms |

---

## Project Structure

```
federated-data-benchmark/
├── data/
│   ├── generate_data.py      # Synthetic data generator
│   ├── schema.py             # Dataclass definitions
│   └── seed_config.yaml      # Seed & row-count configuration
├── pipelines/
│   ├── pandas_pipeline.py        # Pure pandas
│   ├── pandas_arrow_pipeline.py  # pandas + Arrow backend
│   └── duckdb_pipeline.py        # DuckDB SQL only
├── benchmark/
│   ├── run_bench.py    # Orchestrates all pipelines and measure peak memory usage
│   ├── timer.py        # Wall-clock timing
│   └── metrics.py      # Result dataclass & JSON store
├── db/
│   └── init_postgres.sql   # Auto-generated DDL + COPY statements
│   └── seed_postgres.sh    # Copies data into Postgres container
├── data/raw/           # Generated CSV files
├── data/parquet/       # Generated Parquet files
├── results/            # Pipeline output CSVs
├── requirements.txt
└── README.md
```

---

## Step-by-Step

### 1. Environment Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Dependencies: `numpy`, `pandas`, `pyarrow`, `psycopg2-binary`, `duckdb`, `psutil`, `PyYAML`, `SQLAlchemy`.

### 2. Start PostgreSQL

```bash
docker run -d --name some-postgres -e POSTGRES_PASSWORD=secret -p 5432:5432 postgres:latest
```

Connection details (used by pipelines and seed script):

| Setting  | Value    |
|----------|----------|
| host     | localhost|
| port     | 5432     |
| dbname   | postgres |
| user     | postgres |
| password | secret   |

If the container already exists but is stopped:

```bash
docker start some-postgres
```

### 3. Generate Data

```bash
python data/generate_data.py
```

This reads `data/seed_config.yaml` and produces:

| Output | Location |
|--------|----------|
| users CSV | `data/raw/users.csv` |
| orders CSV | `data/raw/orders.csv` |
| events CSV | `data/raw/events.csv` |
| users Parquet | `data/parquet/users.parquet` |
| orders Parquet | `data/parquet/orders.parquet` |
| events Parquet | `data/parquet/events.parquet` |
| Postgres DDL + COPY | `db/init_postgres.sql` |

Data is deterministic (seed `42`). Referential integrity is enforced: every `orders.user_id` and `events.user_id` references an existing `users.id`.

#### Controlling Data Volume

Edit `data/seed_config.yaml` before generating:

```yaml
seed: 42
counts:
  users: 1000000
  orders: 10000000
  events: 100000000
```

Then re-run `python data/generate_data.py` and re-seed Postgres.

### 4. Seed PostgreSQL

```bash
bash db/seed_postgres.sh
```

This script:
1. Creates `/tmp/data/raw/` inside the container
2. Copies `db/init_postgres.sql` and all CSV files into the container
3. Runs the SQL to create tables and `COPY` data from CSV

The generated `db/init_postgres.sql` contains `DROP TABLE IF EXISTS` statements, so re-running is idempotent.

### 5. Run Pipelines Individually

Each pipeline is self-contained and writes its own result CSV.

```bash
python pipelines/pandas_pipeline.py          # → results/pandas_results.csv
python pipelines/pandas_arrow_pipeline.py    # → results/pandas_arrow_results.csv
python pipelines/duckdb_pipeline.py          # → results/duckdb_results.csv
```

Each pipeline performs the same logical operations:

1. **Load** from three sources (CSV → users, Postgres → orders, Parquet → events)
2. **Preprocess** events: filter by event type and duration, derive `is_mobile` / `is_engaged` flags
3. **Aggregate** events at session level, then user level
4. **Aggregate** orders at user level
5. **Join** users × event-features × order-features
6. **Final aggregation** per country: `total_orders`, `avg_order_amount`, `total_events`

The pipelines differ only in *how* they execute these steps — not in what they compute.

### 6. Run the Benchmark

```bash
python benchmark/run_bench.py
```

The benchmark runner:
1. Executes each pipeline as a subprocess (isolated memory space)
2. Measures **wall-clock time** via `time.perf_counter()`
3. Samples **peak RSS memory** every 10ms via `psutil` on the child PID
4. Saves per-pipeline JSON to `benchmark/{name}_result.json`
5. Writes `benchmark/summary.json` with all results

Example output:

```
============================================================
Running: pandas
============================================================
Wall time: 12.345s
Peak memory: 1234.56 MB

============================================================
Running: arrow
============================================================
Wall time: 10.123s
Peak memory: 1100.00 MB

============================================================
Running: duckdb
============================================================
Wall time: 3.456s
Peak memory: 800.00 MB

============================================================
Summary
============================================================
pandas       |   12.345s |    1234.56 MB
arrow        |   10.123s |    1100.00 MB
duckdb       |    3.456s |     800.00 MB

Results saved to /path/to/benchmark/summary.json
```

---

## Interpreting Results

### Output Files

| File | Contents |
|------|----------|
| `results/pandas_results.csv` | Per-country aggregation from pandas pipeline |
| `results/pandas_arrow_results.csv` | Same, from pandas+Arrow pipeline |
| `results/duckdb_results.csv` | Same, from DuckDB pipeline |
| `benchmark/pandas_result.json` | Timing + memory for pandas run |
| `benchmark/arrow_result.json` | Timing + memory for arrow run |
| `benchmark/duckdb_result.json` | Timing + memory for DuckDB run |
| `benchmark/summary.json` | All results in one file |

### What to Compare

- **Wall time** — end-to-end latency. DuckDB typically wins because it avoids materializing intermediate DataFrames in Python memory.
- **Peak memory** — RSS high-water mark. Arrow-backed pandas often uses less memory than native pandas due to more efficient columnar representation.
- **Result correctness** — all three CSVs should produce identical `country`, `total_orders`, `avg_order_amount`, and `total_events` values (minor floating-point differences in `avg_order_amount` are expected).

---

## Benchmark Results

Data volume: **1M users, 10M orders, 100M events** (seed 42)

Two consecutive runs on the same machine:

| Pipeline | Run 1 (Time) | Run 1 (Memory) | Run 2 (Time) | Run 2 (Memory) | Avg Time | Avg Memory |
|----------|-------------|----------------|-------------|----------------|----------|------------|
| pandas   | 134.79s     | 6,153 MB       | 133.96s     | 6,480 MB       | 134.4s   | 6,317 MB   |
| arrow    | 136.72s     | 7,284 MB       | 133.07s     | 6,859 MB       | 134.9s   | 7,072 MB   |
| duckdb   | 4.90s       | 3,152 MB       | 4.77s       | 3,105 MB       | 4.84s    | 3,129 MB   |

### Observations

- **DuckDB is ~28x faster and uses ~50% less memory** than either pandas variant. It avoids materializing intermediate DataFrames in Python entirely, executing all joins and aggregations in a single compiled SQL pass.

- **Arrow provides no meaningful speedup or memory savings** — it's essentially identical to native pandas in wall time and actually uses *more* peak memory. This is not a flaw in Arrow itself, but a consequence of how pandas uses it.

### Why Arrow Didn't Help

The `dtype_backend="pyarrow"` option changes how data is *stored* in memory, not how pandas *executes* operations. The pipeline is dominated by `groupby`, `merge`, and filtering — all of which still run through pandas' Python-level code paths regardless of the underlying dtype.

Specifically:

1. **Groupby is not vectorized.** Pandas `groupby().agg()` iterates over groups in Python. Arrow-backed columns don't change this — the grouping logic, aggregation dispatch, and result construction all happen at the Python level.

2. **Merge creates intermediate copies.** The join operations materialize full intermediate DataFrames regardless of dtype backend. Arrow storage doesn't eliminate these copies.

3. **Filtering overhead.** Boolean indexing on Arrow-backed columns requires converting the Arrow boolean mask back to numpy for pandas' internal indexing, adding conversion overhead that offsets any storage benefit.

4. **String columns are already compact.** The events table has many string columns (`event_type`, `device`, `os`, `browser`, `session_id`, `page`, `referrer`). Pandas already uses efficient string interning, so Arrow's string storage doesn't save much here.

5. **The bottleneck is Python dispatch, not memory bandwidth.** With 100M event rows, the dominant cost is pandas operations still execute through Python-controlled orchestration layers, even when the underlying buffers are Arrow-backed — not cache misses or memory allocation. Arrow can't help with that.

Arrow would shine in a system that executes operations natively on Arrow data (Polars, DuckDB, or a true Arrow compute engine). In pandas, it's a storage format, not an execution engine.

---

## Design Decisions

- **No shared source abstractions.** Each pipeline loads data independently. Shared layers hide the differences this benchmark measures.
- **No intermediate pandas in DuckDB.** All joins and aggregations execute in SQL. Only the final result is written to CSV via DuckDB's native `to_csv()`.
- **Arrow at ingestion, not conversion.** The pandas+Arrow pipeline sets `dtype_backend="pyarrow"` during `read_csv`, `read_sql_query`, and `read_parquet` — not via post-hoc `convert_dtypes()`.
- **Isolated subprocesses.** The benchmark runner spawns each pipeline as a separate process so memory measurements reflect true per-pipeline consumption, not cumulative growth.

---

## Troubleshooting

**Postgres connection refused**
- Verify the container is running: `docker ps | grep some-postgres`
- Check port mapping: `docker port some-postgres` should show `5432/tcp -> 0.0.0.0:5432`

**DuckDB postgres extension fails**
- DuckDB's `postgres` extension requires network access to localhost:5432 from the Python process. Ensure Postgres is running and reachable.

**Memory measurements show 0 MB**
- Ensure `psutil` is installed: `pip install psutil`

**Seed script fails to copy files**
- The script uses `docker cp` which requires the container to be running. Start it first.

**Out of disk space**
- The default config generates ~100M events. At 100M rows the Parquet and CSV files are several GB. Reduce counts in `seed_config.yaml` and regenerate.
