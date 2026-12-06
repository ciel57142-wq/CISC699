"""Crash-consistency experiment: is the multi-model order write all-or-nothing?

For each system a child process places orders (compare.py W1) as fast as it
can and prints each order id once the write call has returned. After a random
0.2 to 0.8 s the parent kills something with SIGKILL:

  client   the application process (all systems)
  server   polydb or PostgreSQL itself; for pg+redis, the Redis server

then restarts what it killed and checks three invariants over everything
written so far:

  atomic    every order document has its marker key and vice versa
  counted   the customers' order counters add up to the number of orders
  durable   every order the child saw acknowledged is present

Usage (run_crash.sh starts the servers and supplies the restart commands):

  python crash.py --system polydb --mode client --trials 30 --out DIR
"""

import argparse
import json
import os
import random
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare  # noqa: E402

N_CUSTOMERS = 200
BASE_OID = 1_000_000


def make(system, a):
    return {"polydb": lambda: compare.PolyDB(a.polydb_port),
            "pg-jsonb": lambda: compare.PgJsonb(a.pg_port, "crash"),
            "pg+redis": lambda: compare.PgRedis(a.pg_port, "crash", a.redis_port)}[system]()


def child(a):
    sysobj = make(a.system, a)
    conn = sysobj.connect()
    rnd = random.Random(a.start)
    oid = a.start
    while True:
        sysobj.place_order(conn, oid, rnd.randrange(1, N_CUSTOMERS + 1), 9.99, 1)
        print(oid, flush=True)
        oid += 1


def state(system, conn):
    if system == "polydb":
        cur = conn.cursor()
        cur.execute(f"SELECT o._id FROM DOCUMENT(orders) o WHERE o._id >= {BASE_OID}")
        docs = {int(r[0]) for r in cur.fetchall()}
        cur.execute("SELECT k.key FROM KV('ordered:') k")
        marks = {int(r[0].split(":")[1]) for r in cur.fetchall()}
        cur.execute("SELECT SUM(order_count) FROM customers")
        total = int(cur.fetchone()[0] or 0)
    elif system == "pg-jsonb":
        cur = conn.cursor()
        cur.execute("SELECT id FROM orders WHERE id >= %s", (BASE_OID,))
        docs = {r[0] for r in cur.fetchall()}
        cur.execute("SELECT key FROM kv WHERE key LIKE 'ordered:%'")
        marks = {int(r[0].split(":")[1]) for r in cur.fetchall()}
        cur.execute("SELECT SUM(order_count) FROM customers")
        total = int(cur.fetchone()[0] or 0)
        conn.commit()
    else:
        pg, r = conn
        cur = pg.cursor()
        cur.execute("SELECT id FROM orders WHERE id >= %s", (BASE_OID,))
        docs = {x[0] for x in cur.fetchall()}
        cur.execute("SELECT SUM(order_count) FROM customers")
        total = int(cur.fetchone()[0] or 0)
        pg.commit()
        marks = {int(k.split(":")[1]) for k in r.scan_iter("ordered:*", count=1000)}
    return docs, marks, total


def connect_retry(sysobj, seconds=30):
    deadline = time.time() + seconds
    while True:
        try:
            return sysobj.connect()
        except Exception:
            if time.time() > deadline:
                raise
            time.sleep(0.2)


def parent(a):
    os.makedirs(a.out, exist_ok=True)
    rnd = random.Random(f"{a.system}-{a.mode}")
    sysobj = make(a.system, a)
    os.system(f"{a.reset} '{a.system}'")
    sysobj.setup(N_CUSTOMERS)
    log = open(os.path.join(a.out, f"crash-{a.system}-{a.mode}.jsonl"), "w")
    acked_all = set()
    bad_trials = 0
    prev = {"docs_without_marker": 0, "markers_without_doc": 0, "counter_minus_orders": 0}
    for t in range(a.trials):
        start = BASE_OID + t * 100_000
        cmd = [sys.executable, os.path.abspath(__file__), "--child", "--system", a.system, "--start", str(start),
               "--polydb-port", str(a.polydb_port), "--pg-port", str(a.pg_port), "--redis-port", str(a.redis_port)]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        delay = rnd.uniform(0.2, 0.8)
        time.sleep(delay)
        if a.mode == "client":
            p.send_signal(signal.SIGKILL)
        else:
            os.system(f"{a.kill_server} '{a.system}'")
            time.sleep(0.3)
            p.kill()
        out, _ = p.communicate()
        acked = {int(x) for x in out.split()}
        acked_all |= acked
        if a.mode == "server":
            os.system(f"{a.restart_server} '{a.system}'")
        conn = connect_retry(sysobj)
        docs, marks, total = state(a.system, conn)
        compare.close([conn])
        row = {"trial": t, "kill_after_s": round(delay, 3), "acked_this_trial": len(acked), "orders": len(docs),
               "docs_without_marker": len(docs - marks), "markers_without_doc": len(marks - docs),
               "counter_minus_orders": total - len(docs), "acked_missing": len(acked_all - docs)}
        # what this trial's crash added (the counts above are cumulative)
        row["new_half_written"] = sum(row[k] - prev[k] for k in prev)
        prev = {k: row[k] for k in prev}
        row["consistent"] = not (row["docs_without_marker"] or row["markers_without_doc"] or row["counter_minus_orders"])
        bad_trials += row["new_half_written"] > 0 or row["acked_missing"] > 0
        log.write(json.dumps(row) + "\n")
        log.flush()
    summary = {"system": a.system, "mode": a.mode, "trials": a.trials, "orders_written": len(docs),
               "trials_that_broke_an_invariant": bad_trials, "half_written_orders": sum(prev.values()),
               "acked_missing": row["acked_missing"], "final": row}
    print(json.dumps(summary), flush=True)
    with open(os.path.join(a.out, "crash-summary.jsonl"), "a") as f:
        f.write(json.dumps(summary) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child", action="store_true")
    ap.add_argument("--system", required=True, choices=["polydb", "pg-jsonb", "pg+redis"])
    ap.add_argument("--mode", default="client", choices=["client", "server"])
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--start", type=int, default=BASE_OID)
    ap.add_argument("--polydb-port", type=int, default=15433)
    ap.add_argument("--pg-port", type=int, default=25432)
    ap.add_argument("--redis-port", type=int, default=26379)
    ap.add_argument("--reset", default="true")
    ap.add_argument("--kill-server", default="true")
    ap.add_argument("--restart-server", default="true")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    child(a) if a.child else parent(a)


if __name__ == "__main__":
    main()
