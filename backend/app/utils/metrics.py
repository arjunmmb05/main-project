import os
import time
from typing import Dict, Any

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

START_TIME = time.time()

def get_system_health() -> Dict[str, Any]:
    uptime = time.time() - START_TIME
    cpu_percent = 0.0
    memory_info = {"total_mb": 0, "used_mb": 0, "percent": 0.0}
    active_threads = 1

    if PSUTIL_AVAILABLE:
        try:
            cpu_percent = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            memory_info = {
                "total_mb": round(mem.total / (1024 * 1024), 1),
                "used_mb": round(mem.used / (1024 * 1024), 1),
                "percent": mem.percent
            }
            proc = psutil.Process()
            active_threads = proc.num_threads()
        except Exception:
            pass

    return {
        "status": "HEALTHY",
        "uptime_seconds": int(uptime),
        "cpu_usage_percent": cpu_percent,
        "memory": memory_info,
        "active_threads": active_threads,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }
