import time
from contextlib import contextmanager
from typing import Generator


class Timer:
    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.elapsed = None

    def start(self) -> None:
        self.start_time = time.perf_counter()
        self.end_time = None
        self.elapsed = None

    def stop(self) -> float:
        if self.start_time is None:
            raise RuntimeError("Timer not started")
        self.end_time = time.perf_counter()
        self.elapsed = self.end_time - self.start_time
        return self.elapsed

    @property
    def elapsed_seconds(self) -> float:
        if self.elapsed is None:
            raise RuntimeError("Timer not stopped")
        return self.elapsed


@contextmanager
def measure_time() -> Generator[Timer, None, None]:
    timer = Timer()
    timer.start()
    yield timer
    timer.stop()