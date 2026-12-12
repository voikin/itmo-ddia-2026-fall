#!/usr/bin/env bash
# 02: семантика блокировки по шагам.
set -e
cd "$(dirname "$0")/.."
mkdir -p results
docker compose --profile tools run --rm bench python lock_demo.py | tee results/01_lock_demo.txt
