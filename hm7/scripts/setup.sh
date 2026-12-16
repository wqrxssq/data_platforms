#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

mkdir -p "$SUPERSET_HOME"
chmod 700 "$SUPERSET_HOME"

if [ ! -f "$SUPERSET_HOME/.env" ]; then
  cat > "$SUPERSET_HOME/.env" <<EOF
export SUPERSET_SECRET_KEY='$(openssl rand -base64 42)'
export SUPERSET_PASSWORD='$(openssl rand -hex 12)'
EOF
  chmod 600 "$SUPERSET_HOME/.env"
  source "$SUPERSET_HOME/.env"
fi

# python3 на хосте без ensurepip, pip ставится в venv через get-pip.py
if [ ! -x "$VENV/bin/pip" ]; then
  python3 -m venv --without-pip "$VENV"
  curl -sSf https://bootstrap.pypa.io/get-pip.py | "$VENV/bin/python" - -q
fi

# Без закреплённых версий из репозитория Superset 6.1.0 не стартует:
# не хватает rich, а свежий flask-caching несовместим с его кешем
curl -sSf "https://raw.githubusercontent.com/apache/superset/$SUPERSET_VERSION/requirements/base.txt" \
  | grep -v '^-e' > "$SUPERSET_HOME/constraints.txt"
"$VENV/bin/pip" install -q -c "$SUPERSET_HOME/constraints.txt" \
  "apache-superset==$SUPERSET_VERSION" psycopg2-binary requests rich
"$VENV/bin/pip" show apache-superset | grep '^Version'

"$VENV/bin/superset" db upgrade
if ! "$VENV/bin/superset" fab list-users 2>/dev/null | grep -q "username:$SUPERSET_USER "; then
  "$VENV/bin/superset" fab create-admin \
    --username "$SUPERSET_USER" --password "$SUPERSET_PASSWORD" \
    --firstname team23 --lastname hw7 --email "$SUPERSET_USER@team23.local"
fi
"$VENV/bin/superset" init

echo "Готово: пользователь $SUPERSET_USER, пароль в $SUPERSET_HOME/.env"
