#!/usr/bin/env bash
# 07: остановить (volume сохранится).
set -e
cd "$(dirname "$0")/.."
docker compose --profile tools down
