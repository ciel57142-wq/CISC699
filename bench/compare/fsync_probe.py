"""Raw flush latency of the disk the benchmark ran on.

Appends 4 KiB and calls fdatasync, N times, in a scratch file next to the
data directories. polydb, PostgreSQL and durable Redis all pay one such flush
per commit, so this number bounds how far the write results can transfer to
another machine: on a laptop SSD or a cloud volume with slower flushes, every
durable arm slows down by roughly the difference.

  python fsync_probe.py DIR [N]
"""

import json
import os
import statistics
import sys
import time

d = sys.argv[1] if len(sys.argv) > 1 else "."
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
path = os.path.join(d, "fsync_probe.tmp")
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_APPEND, 0o600)
block = b"\xa5" * 4096
lat = []
try:
    for _ in range(n):
        os.write(fd, block)
        t0 = time.perf_counter_ns()
        os.fdatasync(fd)
        lat.append((time.perf_counter_ns() - t0) / 1e6)
finally:
    os.close(fd)
    os.remove(path)
lat.sort()
print(json.dumps({"flushes": n, "median_ms": round(statistics.median(lat), 4), "p95_ms": round(lat[int(0.95 * n)], 4),
                  "max_ms": round(lat[-1], 4), "dir": os.path.abspath(d)}))
