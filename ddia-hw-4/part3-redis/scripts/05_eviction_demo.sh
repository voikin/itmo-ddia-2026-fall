#!/usr/bin/env bash
# 05: noeviction при заполнении maxmemory.
set -e
cd "$(dirname "$0")/.."
mkdir -p results
docker compose --profile tools run --rm bench python eviction_demo.py | tee results/05_eviction_noeviction.txt
