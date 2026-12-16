#!/usr/bin/env bash
set -euo pipefail

HM7_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

SUPERSET_VERSION=6.1.0
SUPERSET_HOME="$HOME/superset-hw7"
SUPERSET_PORT=18123
SUPERSET_URL="http://127.0.0.1:$SUPERSET_PORT"
SUPERSET_USER=user23
VENV="$SUPERSET_HOME/.venv"

export SUPERSET_CONFIG_PATH="$HM7_DIR/conf/superset_config.py"
export SUPERSET_HOME SUPERSET_URL SUPERSET_USER
export FLASK_APP=superset

[ -f "$SUPERSET_HOME/.env" ] && source "$SUPERSET_HOME/.env"

PG_HOST=team-05-nn
PG_DB=idp
PG_USER=team23

psql_q() {
  source /usr/cloudberry-db/cloudberry-env.sh
  psql -h "$PG_HOST" -U "$PG_USER" -d "$PG_DB" -v ON_ERROR_STOP=1 "$@"
}
