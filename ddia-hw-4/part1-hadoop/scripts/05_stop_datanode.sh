#!/bin/bash
# уронить datanode3, подождать пока nn его похоронит
set -e
cd "$(dirname "$0")/.."
docker compose stop datanode3
echo "waiting 180s..."
sleep 180
