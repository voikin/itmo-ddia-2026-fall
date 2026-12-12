#!/bin/bash
# вернуть datanode3, подождать дорепликации
set -e
cd "$(dirname "$0")/.."
docker compose start datanode3
echo "waiting 150s..."
sleep 150
