#!/usr/bin/env bash
# down (данные остаются, down -v = снос)
cd "$(dirname "$0")/.." && docker compose down
