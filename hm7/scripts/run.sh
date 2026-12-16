#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
./setup.sh
./start.sh
./build.sh
./check.sh
