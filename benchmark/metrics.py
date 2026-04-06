import json
from dataclasses import dataclass, asdict
from typing import Optional
import os


@dataclass
class BenchmarkResult:
    pipeline: str
    wall_time_seconds: float
    peak_memory_mb: float
    timestamp: Optional[str] = None


class ResultsStore:
    def __init__(self, results_dir: str):
        self.results_dir = results_dir

    def save(self, result: BenchmarkResult) -> None:
        os.makedirs(self.results_dir, exist_ok=True)
        filepath = os.path.join(self.results_dir, f"{result.pipeline}_result.json")
        with open(filepath, "w") as f:
            json.dump(asdict(result), f, indent=2)

    def load(self, pipeline: str) -> Optional[BenchmarkResult]:
        filepath = os.path.join(self.results_dir, f"{pipeline}_result.json")
        if not os.path.exists(filepath):
            return None
        with open(filepath, "r") as f:
            data = json.load(f)
        return BenchmarkResult(**data)

    def load_all(self) -> list[BenchmarkResult]:
        results = []
        for filename in os.listdir(self.results_dir):
            if filename.endswith("_result.json"):
                pipeline = filename.replace("_result.json", "")
                result = self.load(pipeline)
                if result:
                    results.append(result)
        return results