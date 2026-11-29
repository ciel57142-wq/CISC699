"""Comparative benchmark: polydb versus the stores it is meant to replace.

Runs one small multi-model application workload against each system through
an unmodified client library, so every system pays the same network and
driver overhead:

  polydb          polydb 0.2.0 server, durable (fsync per commit), via its PostgreSQL port
  polydb-memory   the same server with --memory (no disk), to isolate the cost of fsync
  pg-jsonb        PostgreSQL 16 alone: rows, a jsonb table and a key-value table
  pg+redis        polyglot: PostgreSQL 16 for rows and documents, Redis 7 for keys

The application is an order system. Every customer is a relational row, every
order a JSON document, and every session or order marker a key.

  W1 place_order   atomic write: bump the customer's counter (row), insert the
                   order (document), set a marker key (key-value)
  W2 point_reads   one primary-key read in each model
  W3 report        cross-model aggregate: revenue and active sessions per country

Usage (servers must already be running; see run_compare.sh):

  python compare.py --sizes 1000 10000 50000 --reps 5 --ops 400 --out results/

Every timing is wall-clock time measured in this client with
time.perf_counter_ns around the client call. Seeds are fixed. Output is one
JSON object per measurement (raw.jsonl) plus a summary CSV.
"""

import argparse
import csv
import inspect
import json
import os
import platform
import random
import statistics
import threading
import time

import psycopg2
import redis

SEED = 699


# ---------------------------------------------------------------- data

def customer(i):
    rnd = random.Random(SEED * 1_000_003 + i)
    return (i, f"customer{i}", ["DE", "FR", "US", "IN", "BR", "JP"][rnd.randrange(6)])


def order(oid, n_customers):
    rnd = random.Random(SEED * 7_919 + oid)
    cid = rnd.randrange(1, n_customers + 1)
    items = rnd.randrange(1, 5)
    return oid, cid, round(rnd.uniform(5, 500), 2), items


# ---------------------------------------------------------------- systems

class PolyDB:
    """polydb through its PostgreSQL listener: one connection, one transaction."""

    name = "polydb"

    def __init__(self, port):
        self.port = port

    def connect(self):
        c = psycopg2.connect(host="127.0.0.1", port=self.port, user="bench", dbname="bench")
        c.autocommit = True  # BEGIN/COMMIT are sent explicitly
        return c

    def setup(self, n):
        c = self.connect()
        cur = c.cursor()
        cur.execute("CREATE TABLE customers (id INT PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL, order_count INT NOT NULL)")
        for start in range(1, n + 1, 1000):
            cur.execute("BEGIN")
            for i in range(start, min(start + 1000, n + 1)):
                cid, name, country = customer(i)
                cur.execute(f"INSERT INTO customers VALUES ({cid}, '{name}', '{country}', 0)")
            cur.execute("COMMIT")
        for start in range(1, 2 * n + 1, 1000):
            cur.execute("BEGIN")
            for oid in range(start, min(start + 1000, 2 * n + 1)):
                o, cid, total, items = order(oid, n)
                cur.execute(f"db.orders.insert({{_id: {o}, customer: {cid}, total: {total}, items: {items}}})")
                if oid % 4 == 0:
                    cur.execute(f"SET session:{cid} active")
            cur.execute("COMMIT")
        c.close()

    @staticmethod
    def place_order(conn, oid, cid, total, items):
        cur = conn.cursor()
        try:
            cur.execute("BEGIN")
            cur.execute(f"UPDATE customers SET order_count = order_count + 1 WHERE id = {cid}")
            cur.execute(f"db.orders.insert({{_id: {oid}, customer: {cid}, total: {total}, items: {items}}})")
            cur.execute(f"SET ordered:{oid} 1")
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise

    @staticmethod
    def point_reads(conn, cid, oid):
        cur = conn.cursor()
        cur.execute(f"SELECT name, country FROM customers WHERE id = {cid}")
        a = cur.fetchall()
        cur.execute(f"SELECT o.total FROM DOCUMENT(orders) o WHERE o._id = {oid}")
        b = cur.fetchall()
        cur.execute(f"GET session:{cid}")
        s = cur.fetchall()
        return a, b, s

    @staticmethod
    def report(conn):
        cur = conn.cursor()
        cur.execute(
            "SELECT c.country, COUNT(*) AS orders, SUM(o.total) AS revenue, COUNT(s.key) AS with_session "
            "FROM customers c JOIN DOCUMENT(orders) o ON o.customer = c.id "
            "LEFT JOIN KV('session:') s ON s.key = 'session:' || CAST(c.id AS TEXT) "
            "GROUP BY c.country ORDER BY c.country")
        return cur.fetchall()


class PolyDBMemory(PolyDB):
    name = "polydb-memory"


class PgJsonb:
    """PostgreSQL alone: the consolidation baseline most teams would pick."""

    name = "pg-jsonb"

    def __init__(self, port, dbname):
        self.port, self.dbname = port, dbname

    def connect(self):
        c = psycopg2.connect(host="127.0.0.1", port=self.port, user="bench", dbname=self.dbname)
        c.autocommit = False
        return c

    def setup(self, n):
        c = self.connect()
        cur = c.cursor()
        cur.execute("CREATE TABLE customers (id INT PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL, order_count INT NOT NULL)")
        cur.execute("CREATE TABLE orders (id INT PRIMARY KEY, body JSONB NOT NULL)")
        cur.execute("CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        cur.executemany("INSERT INTO customers VALUES (%s, %s, %s, 0)", [customer(i) for i in range(1, n + 1)])
        rows, kv = [], {}
        for oid in range(1, 2 * n + 1):
            o, cid, total, items = order(oid, n)
            rows.append((o, json.dumps({"customer": cid, "total": total, "items": items})))
            if oid % 4 == 0:
                kv[f"session:{cid}"] = "active"
        cur.executemany("INSERT INTO orders VALUES (%s, %s)", rows)
        cur.executemany("INSERT INTO kv VALUES (%s, %s)", list(kv.items()))
        c.commit()
        cur.execute("ANALYZE")
        c.commit()
        c.close()

    @staticmethod
    def place_order(conn, oid, cid, total, items):
        cur = conn.cursor()
        try:
            cur.execute("UPDATE customers SET order_count = order_count + 1 WHERE id = %s", (cid,))
            cur.execute("INSERT INTO orders VALUES (%s, %s)", (oid, json.dumps({"customer": cid, "total": total, "items": items})))
            cur.execute("INSERT INTO kv VALUES (%s, '1') ON CONFLICT (key) DO UPDATE SET value = '1'", (f"ordered:{oid}",))
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    @staticmethod
    def point_reads(conn, cid, oid):
        cur = conn.cursor()
        cur.execute("SELECT name, country FROM customers WHERE id = %s", (cid,))
        a = cur.fetchall()
        cur.execute("SELECT (body->>'total')::float FROM orders WHERE id = %s", (oid,))
        b = cur.fetchall()
        cur.execute("SELECT value FROM kv WHERE key = %s", (f"session:{cid}",))
        s = cur.fetchall()
        conn.commit()
        return a, b, s

    @staticmethod
    def report(conn):
        cur = conn.cursor()
        cur.execute(
            "SELECT c.country, COUNT(*), SUM((o.body->>'total')::float), COUNT(s.key) "
            "FROM customers c JOIN orders o ON (o.body->>'customer')::int = c.id "
            "LEFT JOIN kv s ON s.key = 'session:' || c.id "
            "GROUP BY c.country ORDER BY c.country")
        r = cur.fetchall()
        conn.commit()
        return r


class PgRedis:
    """Polyglot persistence: PostgreSQL for rows and documents, Redis for keys.

    The two commits are separate; nothing makes them atomic together.
    """

    name = "pg+redis"

    def __init__(self, pg_port, dbname, redis_port):
        self.pg = PgJsonb(pg_port, dbname)
        self.redis_port = redis_port

    def connect(self):
        return (self.pg.connect(), redis.Redis(host="127.0.0.1", port=self.redis_port, decode_responses=True))

    def setup(self, n):
        c = self.pg.connect()
        cur = c.cursor()
        cur.execute("CREATE TABLE customers (id INT PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL, order_count INT NOT NULL)")
        cur.execute("CREATE TABLE orders (id INT PRIMARY KEY, body JSONB NOT NULL)")
        cur.executemany("INSERT INTO customers VALUES (%s, %s, %s, 0)", [customer(i) for i in range(1, n + 1)])
        rows, kv = [], {}
        for oid in range(1, 2 * n + 1):
            o, cid, total, items = order(oid, n)
            rows.append((o, json.dumps({"customer": cid, "total": total, "items": items})))
            if oid % 4 == 0:
                kv[f"session:{cid}"] = "active"
        cur.executemany("INSERT INTO orders VALUES (%s, %s)", rows)
        c.commit()
        cur.execute("ANALYZE")
        c.commit()
        c.close()
        r = redis.Redis(host="127.0.0.1", port=self.redis_port)
        r.flushall()
        pipe = r.pipeline(transaction=False)
        for k, v in kv.items():
            pipe.set(k, v)
        pipe.execute()

    @staticmethod
    def place_order(conn, oid, cid, total, items):
        pg, r = conn
        cur = pg.cursor()
        try:
            cur.execute("UPDATE customers SET order_count = order_count + 1 WHERE id = %s", (cid,))
            cur.execute("INSERT INTO orders VALUES (%s, %s)", (oid, json.dumps({"customer": cid, "total": total, "items": items})))
            pg.commit()
        except Exception:
            pg.rollback()
            raise
        # A crash here leaves the order in PostgreSQL with no marker in Redis.
        r.set(f"ordered:{oid}", "1")

    @staticmethod
    def point_reads(conn, cid, oid):
        pg, r = conn
        cur = pg.cursor()
        cur.execute("SELECT name, country FROM customers WHERE id = %s", (cid,))
        a = cur.fetchall()
        cur.execute("SELECT (body->>'total')::float FROM orders WHERE id = %s", (oid,))
        b = cur.fetchall()
        pg.commit()
        s = r.get(f"session:{cid}")
        return a, b, s

    @staticmethod
    def report(conn):
        pg, r = conn
        cur = pg.cursor()
        cur.execute(
            "SELECT c.id, c.country, (o.body->>'total')::float "
            "FROM customers c JOIN orders o ON (o.body->>'customer')::int = c.id")
        rows = cur.fetchall()
        pg.commit()
        ids = sorted({cid for cid, _, _ in rows})
        sessions = {}
        for start in range(0, len(ids), 5000):
            chunk = ids[start:start + 5000]
            for cid, v in zip(chunk, r.mget([f"session:{c}" for c in chunk])):
                sessions[cid] = v is not None
        agg = {}
        for cid, country, total in rows:
            n, rev, ws = agg.get(country, (0, 0.0, 0))
            agg[country] = (n + 1, rev + total, ws + (1 if sessions[cid] else 0))
        return [(k, *agg[k]) for k in sorted(agg)]


# ---------------------------------------------------------------- measurement

def pct(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summarize(lat_ns, elapsed_s):
    ms = [x / 1e6 for x in lat_ns]
    return {"n_ops": len(ms), "median_ms": statistics.median(ms), "p25_ms": pct(ms, 0.25), "p75_ms": pct(ms, 0.75),
            "p95_ms": pct(ms, 0.95), "throughput_ops_s": len(ms) / elapsed_s if elapsed_s else None}


def run_writes(system, n, ops, clients, next_oid):
    """W1: `ops` orders split across `clients` threads, each with its own connection."""
    conns = [system.connect() for _ in range(clients)]
    per = ops // clients
    lat = [[] for _ in range(clients)]
    errors = [0] * clients

    def worker(k):
        rnd = random.Random(SEED + k + next_oid)
        for j in range(per):
            oid = next_oid + k * per + j
            cid = rnd.randrange(1, n + 1)
            t0 = time.perf_counter_ns()
            while True:
                try:
                    system.place_order(conns[k], oid, cid, 19.99, 2)
                    break
                except Exception:  # serialization conflict: retry, as an application would
                    errors[k] += 1
            lat[k].append(time.perf_counter_ns() - t0)

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(clients)]
    t0 = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - t0
    close(conns)
    out = summarize([x for l in lat for x in l], elapsed)
    out["retries"] = sum(errors)
    return out, next_oid + per * clients


def run_reads(system, n, ops):
    conn = system.connect()
    rnd = random.Random(SEED + 1)
    lat = []
    t0 = time.perf_counter()
    for _ in range(ops):
        cid, oid = rnd.randrange(1, n + 1), rnd.randrange(1, 2 * n + 1)
        s = time.perf_counter_ns()
        system.point_reads(conn, cid, oid)
        lat.append(time.perf_counter_ns() - s)
    elapsed = time.perf_counter() - t0
    close([conn])
    return summarize(lat, elapsed)


def run_report(system, times):
    conn = system.connect()
    lat, result = [], None
    t0 = time.perf_counter()
    for _ in range(times):
        s = time.perf_counter_ns()
        result = system.report(conn)
        lat.append(time.perf_counter_ns() - s)
    elapsed = time.perf_counter() - t0
    close([conn])
    return summarize(lat, elapsed), result


def close(conns):
    for c in conns:
        for x in (c if isinstance(c, tuple) else (c,)):
            x.close()


def normalise(rows):
    """Report rows as (country, orders, revenue rounded to cents, with_session) for comparison."""
    return [(r[0], int(r[1]), round(float(r[2]), 2), int(r[3])) for r in rows]


def effort():
    """Lines of application code for the atomic write, per system (RQ5)."""
    out = {}
    for cls in (PolyDB, PgJsonb, PgRedis):
        src = inspect.getsource(cls.place_order).splitlines()
        body = [l for l in src if l.strip() and not l.strip().startswith(("#", "@", "def "))]
        out[cls.name] = {"lines": len(body), "clients": 2 if cls is PgRedis else 1,
                         "commits": 2 if cls is PgRedis else 1, "atomic": cls is not PgRedis}
    return out


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=[1000, 10000])
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--ops", type=int, default=400, help="W1 and W2 operations per repetition")
    ap.add_argument("--reports", type=int, default=5, help="W3 runs per repetition")
    ap.add_argument("--clients", type=int, nargs="+", default=[1, 4])
    ap.add_argument("--systems", nargs="+", default=["polydb", "polydb-memory", "pg-jsonb", "pg+redis"])
    ap.add_argument("--polydb-port", type=int, default=15433)
    ap.add_argument("--polydb-memory-port", type=int, default=15434)
    ap.add_argument("--pg-port", type=int, default=25432)
    ap.add_argument("--redis-port", type=int, default=26379)
    ap.add_argument("--reset", default=None, help="command run before loading each (system, size); see run_compare.sh")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    raw = open(os.path.join(a.out, "raw.jsonl"), "w")
    meta = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": platform.python_version(),
            "psycopg2": psycopg2.__version__, "redis_py": redis.__version__, "platform": platform.platform(),
            "args": vars(a), "seed": SEED, "effort": effort()}
    json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=2)
    reports = {}

    for size in a.sizes:
        for name in a.systems:
            if a.reset:
                os.system(f"{a.reset} '{name}' {size}")
            db = f"bench_{size}"
            system = {"polydb": lambda: PolyDB(a.polydb_port),
                      "polydb-memory": lambda: PolyDBMemory(a.polydb_memory_port),
                      "pg-jsonb": lambda: PgJsonb(a.pg_port, db),
                      "pg+redis": lambda: PgRedis(a.pg_port, db, a.redis_port)}[name]()
            t0 = time.perf_counter()
            system.setup(size)
            load_s = time.perf_counter() - t0
            print(f"[{name} n={size}] loaded in {load_s:.1f}s", flush=True)
            raw.write(json.dumps({"system": name, "size": size, "workload": "load", "seconds": load_s}) + "\n")
            next_oid = 10_000_000
            for rep in range(a.reps):
                for clients in a.clients:
                    w1, next_oid = run_writes(system, size, a.ops, clients, next_oid)
                    raw.write(json.dumps({"system": name, "size": size, "workload": "W1_place_order",
                                          "clients": clients, "rep": rep, **w1}) + "\n")
                w2 = run_reads(system, size, a.ops)
                raw.write(json.dumps({"system": name, "size": size, "workload": "W2_point_reads",
                                      "clients": 1, "rep": rep, **w2}) + "\n")
                w3, result = run_report(system, a.reports)
                raw.write(json.dumps({"system": name, "size": size, "workload": "W3_report",
                                      "clients": 1, "rep": rep, **w3}) + "\n")
                raw.flush()
                if rep == 0:
                    reports[(name, size)] = normalise(result)
                print(f"  rep {rep}: W1 {w1['median_ms']:.2f} ms  W2 {w2['median_ms']:.2f} ms  W3 {w3['median_ms']:.1f} ms", flush=True)

    # The report must give the same answer on every system (checked before
    # any of the W1 writes changed the counters: W3 does not read them).
    agree = {}
    for size in a.sizes:
        answers = {n: reports[(n, size)] for n in a.systems if (n, size) in reports}
        base = next(iter(answers.values()))
        agree[size] = {n: ans == base for n, ans in answers.items()}
    json.dump({"report_answers_agree": {str(k): v for k, v in agree.items()},
               "answers": {f"{n}@{s}": r for (n, s), r in reports.items()}},
              open(os.path.join(a.out, "agreement.json"), "w"), indent=2)
    print("report answers agree:", agree)

    # summary: median over repetitions of each repetition's median
    rows = [json.loads(l) for l in open(os.path.join(a.out, "raw.jsonl"))]
    groups = {}
    for r in rows:
        if r["workload"] == "load":
            continue
        groups.setdefault((r["system"], r["size"], r["workload"], r["clients"]), []).append(r)
    with open(os.path.join(a.out, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["system", "size", "workload", "clients", "reps", "median_ms", "min_rep_median_ms",
                    "max_rep_median_ms", "median_p95_ms", "median_throughput_ops_s", "total_retries"])
        for (s, n, wl, c), rs in sorted(groups.items()):
            meds = [r["median_ms"] for r in rs]
            w.writerow([s, n, wl, c, len(rs), round(statistics.median(meds), 3), round(min(meds), 3), round(max(meds), 3),
                        round(statistics.median(r["p95_ms"] for r in rs), 3),
                        round(statistics.median(r["throughput_ops_s"] for r in rs), 1),
                        sum(r.get("retries", 0) for r in rs)])
    print("wrote", os.path.join(a.out, "summary.csv"))


if __name__ == "__main__":
    main()
