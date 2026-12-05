#!/bin/bash
# Container entrypoint for the Hugging Face Space: local Postgres (loopback only, ephemeral),
# migrations, showcase seed, then API + UI on $PORT (default 7860; Render sets PORT).
set -e
export PATH="$(ls -d /usr/lib/postgresql/*/bin | head -1):$PATH" PGDATA=/tmp/pgdata
[ -s "$PGDATA/PG_VERSION" ] || initdb -D "$PGDATA" -U traceforge --auth=trust >/dev/null
pg_ctl -D "$PGDATA" -o "-k /tmp -p 5432 -c listen_addresses=127.0.0.1" -w -l /tmp/pg.log start
createdb -h 127.0.0.1 -U traceforge traceforge 2>/dev/null || true
cd /src/backend
alembic upgrade head
python -m traceforge.showcase_seed
exec uvicorn serve:root --app-dir /src/deploy/hf --host 0.0.0.0 --port "${PORT:-7860}"
