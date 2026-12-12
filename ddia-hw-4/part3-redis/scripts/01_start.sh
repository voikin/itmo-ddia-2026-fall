#!/usr/bin/env bash
# 01: поднять Redis.
set -e
cd "$(dirname "$0")/.."
docker compose up -d
until docker compose exec redis redis-cli ping 2>/dev/null | grep -q PONG; do sleep 1; done
echo "Redis готов:"
docker compose exec redis redis-cli CONFIG GET appendonly appendfsync maxmemory maxmemory-policy
