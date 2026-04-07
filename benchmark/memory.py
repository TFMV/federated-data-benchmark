import resource
import sys


def get_peak_memory_mb() -> float:
    """Returns peak RSS of the current process in MB.

    macOS reports ru_maxrss in bytes, Linux in KB.
    """
    ru = resource.getrusage(resource.RUSAGE_SELF)
    if sys.platform == "darwin":
        return ru.ru_maxrss / (1024 * 1024)
    else:
        return ru.ru_maxrss / 1024
