#!/usr/bin/env bash
# 04: MONITOR и INFO stats во время короткой нагрузки.
# MONITOR сам по себе нагрузка на Redis, поэтому прогон отдельный от 03.
set -e
cd "$(dirname "$0")/.."
mkdir -p results

MON_LOG=results/03_monitor_during_load.txt
docker compose exec -T redis sh -c 'timeout 15 redis-cli monitor' > "$MON_LOG" 2>&1 &
MON_PID=$!

sleep 1
docker compose --profile tools run --rm bench python lock_bench.py --cycles 250 \
  | tee results/03_bench_short_run.txt &
BENCH_PID=$!

sleep 5
echo '$ redis-cli INFO stats (в момент нагрузки)'
docker compose exec redis redis-cli INFO stats | tee results/04_info_stats_under_load.txt

wait $BENCH_PID
wait $MON_PID || true

TOTAL=$(wc -l < "$MON_LOG" | tr -d ' ')
echo
echo "----- MONITOR, первые 20 команд -----"
head -n 20 "$MON_LOG"
echo "  ..."
echo "----- MONITOR, последние 5 -----"
tail -n 5 "$MON_LOG"
echo "----- всего команд в MONITOR: $TOTAL -----"

# полный лог большой, в репозиторий кладем фрагмент
FRAG=$(mktemp)
{
  head -n 500 "$MON_LOG"
  echo "... (опущено $((TOTAL - 600)) строк) ..."
  tail -n 100 "$MON_LOG"
} > "$FRAG"
mv "$FRAG" "$MON_LOG"
