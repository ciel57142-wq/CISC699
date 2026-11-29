"""Before/after measurement of the expression hash join (commit 936ab44).

Runs the cross-model report (compare.py W3) on two polydb binaries, one built
before the planner change and one after, over the same generated data at
several sizes. Each binary is started with --memory so disk speed plays no
part; each size is loaded once and the report is run --runs times.

  python join_scaling.py --before OLD_BINARY --after NEW_BINARY --out DIR
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare  # noqa: E402


def measure(binary, size, runs, port, timeout_s):
    srv = subprocess.Popen([binary, "serve", "--memory", "--port", "off", "--redis-port", "off", "--mongo-port", "off",
                            "--pg-port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(0.7)
        s = compare.PolyDB(port)
        s.setup(size)
        conn = s.connect()
        times, answer = [], None
        for _ in range(runs):
            t0 = time.perf_counter()
            answer = s.report(conn)
            times.append((time.perf_counter() - t0) * 1000)
            if sum(times) > timeout_s * 1000:  # quadratic cases: stop early, keep what was measured
                break
        conn.close()
        return times, compare.normalise(answer)
    finally:
        srv.kill()
        srv.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--sizes", type=int, nargs="+", default=[500, 1000, 2000, 5000, 10000, 20000])
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--budget", type=float, default=120, help="seconds per (binary, size) before stopping early")
    ap.add_argument("--port", type=int, default=15460)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for size in a.sizes:
        res = {}
        for label, binary in (("before", a.before), ("after", a.after)):
            times, answer = measure(binary, size, a.runs, a.port, a.budget)
            res[label] = answer
            row = {"binary": label, "customers": size, "orders": 2 * size, "runs": len(times),
                   "median_ms": statistics.median(times), "min_ms": min(times), "max_ms": max(times)}
            rows.append(row)
            print(json.dumps(row), flush=True)
        rows.append({"customers": size, "answers_identical": res["before"] == res["after"]})
        print(json.dumps(rows[-1]), flush=True)
    with open(os.path.join(a.out, "join-scaling.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
