import threading
import time
import psutil
import os


class MemoryMonitor:
    def __init__(self, interval=0.01):
        self.interval = interval
        self.peak_mb = 0
        self._running = False

    def _sample(self):
        process = psutil.Process(os.getpid())
        while self._running:
            rss = process.memory_info().rss / (1024 * 1024)
            if rss > self.peak_mb:
                self.peak_mb = rss
            time.sleep(self.interval)

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        self._thread.join()

    def get_peak_mb(self):
        return self.peak_mb
