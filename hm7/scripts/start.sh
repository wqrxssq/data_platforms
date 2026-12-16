#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

PID_FILE="$SUPERSET_HOME/gunicorn.pid"

if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Superset уже запущен: $SUPERSET_URL"
  exit 0
fi

"$VENV/bin/gunicorn" --daemon --pid "$PID_FILE" \
  --bind "127.0.0.1:$SUPERSET_PORT" --workers 1 --threads 4 --timeout 120 \
  --access-logfile "$SUPERSET_HOME/access.log" --error-logfile "$SUPERSET_HOME/error.log" \
  "superset.app:create_app()"

for _ in $(seq 60); do
  if [ "$(curl -s "$SUPERSET_URL/health")" = "OK" ]; then
    echo "Superset запущен: $SUPERSET_URL"
    exit 0
  fi
  sleep 2
done
echo "Superset не ответил за 120 секунд, см. $SUPERSET_HOME/error.log" >&2
exit 1
