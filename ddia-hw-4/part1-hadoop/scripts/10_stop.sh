#!/bin/bash
# остановить кластер (данные в volume остаются)
set -e
cd "$(dirname "$0")/.."
docker compose --profile jobs down
