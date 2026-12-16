#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

PID_FILE="$SUPERSET_HOME/gunicorn.pid"
if [ -f "$PID_FILE" ] && kill "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Superset остановлен"
else
  echo "Superset не запущен"
fi
