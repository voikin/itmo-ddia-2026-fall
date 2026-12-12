#!/usr/bin/env bash
# три аналитических запроса от analyst_ro, выводы в results/
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p results

Q() {
  docker compose exec -T clickhouse clickhouse-client \
    --user analyst_ro --password analyst-ro-2026 --time --format PrettyCompactMonoBlock \
    --query "$(cat "$1")" > "results/$2" 2>&1
  cat "results/$2"
}

echo "== 1. События по event_type и часу:"
Q queries/01_events_by_hour.sql 01_events_by_hour.txt | sed -n '1,10p'
echo "  ... всего $(grep -c . results/01_events_by_hour.txt) строк (results/01_events_by_hour.txt)"

echo "== 2. Топ-10 пользователей по amount среди purchase:"
Q queries/02_top_users.sql 02_top_users.txt

echo "== 3. Квантили amount по странам:"
Q queries/03_quantiles.sql 03_quantiles_by_country.txt
