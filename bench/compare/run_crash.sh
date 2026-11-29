#!/usr/bin/env bash
# Runs the crash-consistency experiment (bench/compare/crash.py) for all three
# systems, killing first the client and then the server. Same servers and
# durability settings as run_compare.sh.
#
#   bash bench/compare/run_crash.sh [OUT_DIR] [TRIALS]
#
# As root, set PGUSER_OS to an ordinary user: PostgreSQL refuses to run as root.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
out="${1:-$root/docs/evidence/compare}"
trials="${2:-30}"
WORK="${WORK:-/tmp/polydb-compare}"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
PGUSER_OS="${PGUSER_OS:-$(id -un)}"
POLYDB="$root/target/release/polydb"
mkdir -p "$WORK" "$out"
rm -f "$out/crash-summary.jsonl"
[ -x "$POLYDB" ] || (cd "$root" && cargo build --release --locked)
[ -d "$WORK/venv" ] || { python3 -m venv "$WORK/venv"; "$WORK/venv/bin/pip" -q install -r "$here/requirements.txt"; }

# Commands, fully expanded, shared by this script and the helpers it writes.
pg_cmd="$PGBIN/pg_ctl -D $WORK/pgdata -o '-p 25432 -k $WORK/pgrun -c listen_addresses=127.0.0.1' -l $WORK/pgrun/pg.log start"
if [ "$PGUSER_OS" = "$(id -un)" ]; then pg_start="$pg_cmd >/dev/null"; else pg_start="su $PGUSER_OS -c \"$pg_cmd\" >/dev/null"; fi
polydb_start="nohup $POLYDB serve $WORK/crash-polydb --port off --redis-port off --mongo-port off --pg-port 15433 >>$WORK/crash-polydb.log 2>&1 &"
redis_start="redis-server --port 26379 --bind 127.0.0.1 --dir $WORK/redis --appendonly yes --appendfsync always --save '' --daemonize yes --logfile $WORK/redis.log"
redis_wait="until redis-cli -p 26379 ping >/dev/null 2>&1; do sleep 0.1; done"

# --- PostgreSQL
if [ ! -f "$WORK/pgdata/PG_VERSION" ]; then
  mkdir -p "$WORK/pgdata" "$WORK/pgrun"; chown "$PGUSER_OS" "$WORK/pgdata" "$WORK/pgrun"
  if [ "$PGUSER_OS" = "$(id -un)" ]; then "$PGBIN/initdb" -D "$WORK/pgdata" -A trust -U bench >/dev/null
  else su "$PGUSER_OS" -c "$PGBIN/initdb -D $WORK/pgdata -A trust -U bench >/dev/null"; fi
fi
"$PGBIN/pg_isready" -h 127.0.0.1 -p 25432 -q || { eval "$pg_start"; sleep 2; }

# --- Redis, durable
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
rm -rf "$WORK/redis"; mkdir -p "$WORK/redis"
eval "$redis_start"; eval "$redis_wait"

# --- helpers called by crash.py
{
  echo '#!/usr/bin/env bash'
  echo 'case "$1" in'
  echo "  polydb) pkill -9 -f 'polydb serve $WORK/crash-polydb' || true; sleep 0.3; rm -rf '$WORK/crash-polydb'; $polydb_start sleep 0.5 ;;"
  echo "  *) psql -h 127.0.0.1 -p 25432 -U bench -d postgres -qc 'DROP DATABASE IF EXISTS crash' -c 'CREATE DATABASE crash'; redis-cli -p 26379 flushall >/dev/null ;;"
  echo 'esac'
} > "$WORK/crash-reset.sh"
{
  echo '#!/usr/bin/env bash'
  echo 'case "$1" in'
  echo "  polydb)   pkill -9 -f 'polydb serve $WORK/crash-polydb' ;;"
  echo "  pg-jsonb) pkill -9 -f 'postgres -D $WORK/pgdata' ;;"
  echo "  pg+redis) pkill -9 -f 'redis-server 127.0.0.1:26379' ;;"
  echo 'esac'
} > "$WORK/crash-kill.sh"
{
  echo '#!/usr/bin/env bash'
  echo 'case "$1" in'
  echo "  polydb)   $polydb_start sleep 0.5 ;;"
  echo "  pg-jsonb) sleep 0.5; rm -f $WORK/pgdata/postmaster.pid $WORK/pgrun/.s.PGSQL.25432 $WORK/pgrun/.s.PGSQL.25432.lock; $pg_start; until $PGBIN/pg_isready -h 127.0.0.1 -p 25432 -q; do sleep 0.2; done ;;"
  echo "  pg+redis) $redis_start; $redis_wait ;;"
  echo 'esac'
} > "$WORK/crash-restart.sh"
chmod +x "$WORK"/crash-*.sh

for mode in client server; do
  for system in polydb pg-jsonb pg+redis; do
    "$WORK/venv/bin/python" "$here/crash.py" --system "$system" --mode "$mode" --trials "$trials" \
      --reset "$WORK/crash-reset.sh" --kill-server "$WORK/crash-kill.sh" --restart-server "$WORK/crash-restart.sh" --out "$out"
  done
done 2>&1 | tee "$out/crash.log"
pkill -f "polydb serve $WORK/crash-polydb" || true
redis-cli -p 26379 shutdown nosave >/dev/null 2>&1 || true
