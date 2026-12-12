#!/usr/bin/env bash
# 06: AOF переживает рестарт.
set -e
cd "$(dirname "$0")/.."
mkdir -p results
{
  echo '$ redis-cli SET hw4:aof-test "before-restart"'
  docker compose exec redis redis-cli SET hw4:aof-test "before-restart"
  echo '$ docker compose restart redis'
  docker compose restart redis
  until docker compose exec redis redis-cli ping 2>/dev/null | grep -q PONG; do sleep 1; done
  echo '$ redis-cli GET hw4:aof-test'
  docker compose exec redis redis-cli GET hw4:aof-test
  echo
  echo '$ redis-cli INFO persistence'
  docker compose exec redis redis-cli INFO persistence
  echo '$ docker compose exec redis ls -lh /data/appendonlydir'
  docker compose exec redis ls -lh /data/appendonlydir
} 2>&1 | tee results/06_persistence_after_restart.txt
