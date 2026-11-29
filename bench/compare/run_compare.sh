#!/usr/bin/env bash
# Runs the comparative benchmark (bench/compare/compare.py) end to end.
#
# Needs: a release build of polydb, PostgreSQL 16 binaries, redis-server 7,
# Python 3 with venv. Starts every server on non-default ports under
# $WORK (default /tmp/polydb-compare) and stops them afterwards.
#
#   bash bench/compare/run_compare.sh [OUT_DIR] [extra compare.py args...]
#
# Durability is equal on purpose: polydb fsyncs every commit, PostgreSQL runs
# with its defaults (fsync=on, synchronous_commit=on), and Redis runs with
# appendonly yes + appendfsync always. polydb-memory is the only arm without
# a disk, and exists to measure what fsync costs polydb.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
out="${1:-$root/docs/evidence/compare}"; shift || true
WORK="${WORK:-/tmp/polydb-compare}"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
PGUSER_OS="${PGUSER_OS:-$(id -un)}"   # PostgreSQL refuses to run as root; set PGUSER_OS=<user> when root
POLYDB="$root/target/release/polydb"
mkdir -p "$WORK" "$out"

[ -x "$POLYDB" ] || (cd "$root" && cargo build --release --locked)
if [ ! -d "$WORK/venv" ]; then
  python3 -m venv "$WORK/venv"
  "$WORK/venv/bin/pip" -q install -r "$here/requirements.txt"
fi

as_pg() { if [ "$PGUSER_OS" = "$(id -un)" ]; then bash -c "$1"; else su "$PGUSER_OS" -c "$1"; fi; }

# --- PostgreSQL
if ! "$PGBIN/pg_isready" -h 127.0.0.1 -p 25432 -q; then
  rm -rf "$WORK/pgdata"; mkdir -p "$WORK/pgdata" "$WORK/pgrun"; chown "$PGUSER_OS" "$WORK/pgdata" "$WORK/pgrun"
  as_pg "$PGBIN/initdb -D $WORK/pgdata -A trust -U bench >/dev/null"
  as_pg "$PGBIN/pg_ctl -D $WORK/pgdata -o '-p 25432 -k $WORK/pgrun -c listen_addresses=127.0.0.1' -l $WORK/pgrun/pg.log start >/dev/null"
  sleep 2
fi

# --- Redis, durable
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
rm -rf "$WORK/redis"; mkdir -p "$WORK/redis"
redis-server --port 26379 --bind 127.0.0.1 --dir "$WORK/redis" --appendonly yes --appendfsync always \
  --save '' --daemonize yes --logfile "$WORK/redis.log"

stop_polydb() { pkill -f "polydb serve .*--pg-port $1" >/dev/null 2>&1 || true; sleep 0.5; }

# Called by compare.py before it loads each (system, size): every arm starts empty.
cat > "$WORK/reset.sh" <<EOF
#!/usr/bin/env bash
set -e
case "\$1" in
  polydb)        pkill -f "polydb serve .*--pg-port 15433" || true; sleep 0.5; rm -rf "$WORK/polydb-data"
                 nohup "$POLYDB" serve "$WORK/polydb-data" --port off --redis-port off --mongo-port off --pg-port 15433 >"$WORK/polydb.log" 2>&1 &
                 sleep 1 ;;
  polydb-memory) pkill -f "polydb serve .*--pg-port 15434" || true; sleep 0.5
                 nohup "$POLYDB" serve --memory --port off --redis-port off --mongo-port off --pg-port 15434 >"$WORK/polydb-mem.log" 2>&1 &
                 sleep 1 ;;
  pg-jsonb|pg+redis)
                 psql -h 127.0.0.1 -p 25432 -U bench -d postgres -qc "DROP DATABASE IF EXISTS bench_\$2" -c "CREATE DATABASE bench_\$2" ;;
esac
EOF
chmod +x "$WORK/reset.sh"

{
  echo "date: $(date -Iseconds)"
  echo "polydb: 0.2.0 commit $(git -C "$root" rev-parse --short HEAD)"
  echo "postgres: $("$PGBIN/postgres" --version)"
  echo "redis: $(redis-server --version)"
  echo "kernel: $(uname -srm)"
  echo "cpu: $(lscpu | sed -n 's/^Model name: *//p') x $(nproc)"
  echo "memory: $(free -h | awk '/Mem:/ {print $2}')"
  echo "filesystem: $(df -T "$WORK" | awk 'NR==2 {print $2, $1}')"
} > "$out/environment.txt"

"$WORK/venv/bin/python" "$here/compare.py" --reset "$WORK/reset.sh" --out "$out" "$@" 2>&1 | tee "$out/run.log"

stop_polydb 15433; stop_polydb 15434
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
echo "results in $out"
