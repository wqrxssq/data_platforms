#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
source /usr/cloudberry-db/cloudberry-env.sh

cp /srv/gpfdist/taxi_small.csv /srv/gpfdist/team23/
psql -h team-05-nn -U team23 -d idp -v ON_ERROR_STOP=1 -f sql/load.sql
psql -h team-05-nn -U team23 -d idp -v ON_ERROR_STOP=1 -f sql/queries.sql
rm -f /srv/gpfdist/team23/taxi_small.csv
