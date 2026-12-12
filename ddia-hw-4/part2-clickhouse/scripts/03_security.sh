#!/usr/bin/env bash
# проверки ограничений analyst_ro + демонстрация квоты.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p results
exec > >(tee results/04_security_and_quota.txt) 2>&1

RO() { docker compose exec -T clickhouse clickhouse-client --user analyst_ro --password analyst-ro-2026 "$@"; }

echo "== SELECT разрешен:"
RO --query "SELECT count() FROM analytics.events"

echo "== INSERT запрещен (readonly):"
RO --query "INSERT INTO analytics.events VALUES (now(),'view',1,'RU',0)" 2>&1 | head -n 2 || true

echo "== DROP TABLE запрещен:"
RO --query "DROP TABLE analytics.events" 2>&1 | head -n 2 || true

echo "== system.users запрещен:"
RO --query "SELECT 1 FROM system.users" 2>&1 | head -n 2 || true

echo "== квота 100 запросов/час, шлем запросы пока не откажет:"
for i in $(seq 1 105); do
  OUT=$(RO --query "SELECT user_id FROM analytics.events LIMIT 1" 2>&1) || true
  if echo "$OUT" | grep -q QUOTA_EXCEEDED; then
    echo "запрос №$i:"
    echo "$OUT" | head -n 2
    exit 0
  fi
done
echo "квота не сработала"; exit 1
