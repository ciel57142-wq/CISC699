#!/usr/bin/env bash
# Memory and disk footprint of each system holding the same data.
#
# Loads N customers and 2N orders (compare.py data) into each system, then
# records the resident memory of its server processes and the size of its
# data directory. Run after run_compare.sh, which leaves PostgreSQL running.
#
#   bash bench/compare/footprint.sh [N] [OUT_FILE]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
n="${1:-100000}"
out="${2:-$root/docs/evidence/compare/footprint.json}"
WORK="${WORK:-/tmp/polydb-compare}"
POLYDB="$root/target/release/polydb"
PY="$WORK/venv/bin/python"

rss_kib() { ps -o rss= -p "$1" | awk '{s+=$1} END {print s+0}'; }
du_kib() { du -sk "$1" | awk '{print $1}'; }

# polydb, durable
pkill -f "polydb serve $WORK/fp-polydb" || true; rm -rf "$WORK/fp-polydb"
"$POLYDB" serve "$WORK/fp-polydb" --port off --redis-port off --mongo-port off --pg-port 15470 >/dev/null 2>&1 &
pid=$!; sleep 1
before=$(rss_kib $pid)
"$PY" -c "import sys; sys.path.insert(0, '$here'); import compare; compare.PolyDB(15470).setup($n)"
p_rss=$(rss_kib $pid); p_disk=$(du_kib "$WORK/fp-polydb")
kill $pid; wait $pid 2>/dev/null || true

# PostgreSQL alone (jsonb + kv table)
psql -h 127.0.0.1 -p 25432 -U bench -d postgres -qc "DROP DATABASE IF EXISTS fp" -c "CREATE DATABASE fp"
"$PY" -c "import sys; sys.path.insert(0, '$here'); import compare; compare.PgJsonb(25432, 'fp').setup($n)"
pg_db=$(psql -h 127.0.0.1 -p 25432 -U bench -d fp -Atc "SELECT pg_database_size('fp')/1024")
pg_rss=$(rss_kib "$(pgrep -d, -f 'postgres')")

# Redis, durable, holding the session keys of the polyglot arm
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
rm -rf "$WORK/fp-redis"; mkdir -p "$WORK/fp-redis"
redis-server --port 26379 --bind 127.0.0.1 --dir "$WORK/fp-redis" --appendonly yes --appendfsync always --save '' --daemonize yes >/dev/null
until redis-cli -p 26379 ping >/dev/null 2>&1; do sleep 0.1; done
psql -h 127.0.0.1 -p 25432 -U bench -d postgres -qc "DROP DATABASE IF EXISTS fp" -c "CREATE DATABASE fp"
"$PY" -c "import sys; sys.path.insert(0, '$here'); import compare; compare.PgRedis(25432, 'fp', 26379).setup($n)"
r_rss=$(rss_kib "$(pgrep -f 'redis-server 127.0.0.1:26379')"); r_disk=$(du_kib "$WORK/fp-redis")
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
psql -h 127.0.0.1 -p 25432 -U bench -d postgres -qc "DROP DATABASE IF EXISTS fp"

cat > "$out" <<EOF
{
  "customers": $n, "orders": $((2 * n)),
  "note": "RSS after loading, in KiB. PostgreSQL RSS is the sum over all its processes and includes shared buffers they touched; its disk figure is pg_database_size of the one database (WAL excluded).",
  "polydb": {"rss_kib": $p_rss, "rss_empty_kib": $before, "data_dir_kib": $p_disk},
  "postgres_all_processes": {"rss_kib": $pg_rss, "database_kib": $pg_db},
  "redis_sessions_only": {"rss_kib": $r_rss, "data_dir_kib": $r_disk}
}
EOF
cat "$out"
