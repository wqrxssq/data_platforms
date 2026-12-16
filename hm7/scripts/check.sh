#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
export SUPERSET_PASSWORD
"$VENV/bin/python" "$HM7_DIR/scripts/dashboard.py" --check | tee "$SUPERSET_HOME/check.log"
