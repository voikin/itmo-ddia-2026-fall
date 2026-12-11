#!/bin/bash
# fsck: блоки и реплики
set -e
cd "$(dirname "$0")/.."
mkdir -p results
{
  echo '$ hdfs dfs -ls -h /data'
  docker compose exec namenode hdfs dfs -ls -h /data
  echo
  echo '$ hdfs fsck /data/events.csv -files -blocks -locations'
  docker compose exec namenode hdfs fsck /data/events.csv -files -blocks -locations
} 2>&1 | tee results/01_fsck_after_upload.txt
