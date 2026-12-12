#!/bin/bash
# поднять кластер, datagen сгенерит файл (~3 мин)
set -e
cd "$(dirname "$0")/.."
docker compose up -d
docker compose logs -f datagen
