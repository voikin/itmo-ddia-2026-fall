#!/usr/bin/env bash
# up + ожидание init-скриптов (schema, users, 10 млн строк)
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose up -d clickhouse
R=0
for i in $(seq 1 180); do
  R=$(docker compose exec -T clickhouse clickhouse-client --password hw4-default-p4ssw0rd \
    --query "SELECT count() FROM analytics.events" 2>/dev/null || echo 0)
  [ "$R" = "10000000" ] && break
  sleep 2
done
[ "$R" = "10000000" ] || { docker logs hw4-clickhouse 2>&1 | tail -n 30; exit 1; }
docker compose exec -T clickhouse clickhouse-client --password hw4-default-p4ssw0rd \
  --query "SELECT name, total_rows FROM system.tables WHERE database = 'analytics' FORMAT PrettyCompact"
