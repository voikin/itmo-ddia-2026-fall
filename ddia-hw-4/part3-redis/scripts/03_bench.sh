#!/usr/bin/env bash
# 03: нагрузка + commandstats.
set -e
cd "$(dirname "$0")/.."
mkdir -p results
docker compose --profile tools run --rm bench python lock_bench.py | tee results/02_bench.txt
echo
echo '$ redis-cli INFO commandstats'
docker compose exec redis redis-cli INFO commandstats | tee -a results/02_bench.txt
