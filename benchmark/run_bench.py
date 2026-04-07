import os
import sys
import subprocess
import json
import time
from dataclasses import asdict
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark.timer import Timer
from benchmark.metrics import BenchmarkResult, ResultsStore


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
BENCHMARK_RESULTS_DIR = os.path.join(BASE_DIR, "benchmark")


PIPELINES = {
    "pandas": "pipelines/pandas_pipeline.py",
    "arrow": "pipelines/pandas_arrow_pipeline.py",
    "duckdb": "pipelines/duckdb_pipeline.py",
}


def run_pipeline(pipeline_name: str, script_path: str) -> BenchmarkResult:
    print(f"\n{'='*60}")
    print(f"Running: {pipeline_name}")
    print(f"{'='*60}")

    timer = Timer()
    timer.start()

    proc = subprocess.Popen(
        [sys.executable, script_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    peak_mem = 0
    try:
        import psutil
        p = psutil.Process(proc.pid)
        while proc.poll() is None:
            try:
                mem = p.memory_info().rss / (1024 * 1024)
                if mem > peak_mem:
                    peak_mem = mem
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            time.sleep(0.01)
    except ImportError:
        pass

    stdout, stderr = proc.communicate()
    elapsed = timer.stop()

    if proc.returncode != 0:
        print(f"STDERR:\n{stderr}")
        raise RuntimeError(f"Pipeline {pipeline_name} failed")

    print(f"Wall time: {elapsed:.3f}s")
    print(f"Peak memory: {peak_mem:.2f} MB")

    return BenchmarkResult(
        pipeline=pipeline_name,
        wall_time_seconds=elapsed,
        peak_memory_mb=peak_mem,
        timestamp=datetime.now().isoformat()
    )


def main():
    results_store = ResultsStore(BENCHMARK_RESULTS_DIR)

    for pipeline_name, script_path in PIPELINES.items():
        full_path = os.path.join(BASE_DIR, script_path)
        result = run_pipeline(pipeline_name, full_path)
        results_store.save(result)

    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")

    all_results = results_store.load_all()

    for r in all_results:
        print(f"{r.pipeline:12} | {r.wall_time_seconds:8.3f}s | {r.peak_memory_mb:10.2f} MB")

    summary_path = os.path.join(BENCHMARK_RESULTS_DIR, "summary.json")
    with open(summary_path, "w") as f:
        json.dump([asdict(r) for r in all_results], f, indent=2)

    print(f"\nResults saved to {summary_path}")


if __name__ == "__main__":
    main()
