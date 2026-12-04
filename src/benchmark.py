"""Stage-by-stage Runtime & Peak RAM profiler."""
import time
import tracemalloc
from contextlib import contextmanager
from typing import Dict, Any


@contextmanager
def track_performance(stage_name: str, store: Dict[str, Any]):
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        yield
    finally:
        elapsed = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        store[stage_name] = {
            "runtime_sec": round(elapsed, 4),
            "peak_ram_mb": round(peak / (1024 * 1024), 2),
        }
