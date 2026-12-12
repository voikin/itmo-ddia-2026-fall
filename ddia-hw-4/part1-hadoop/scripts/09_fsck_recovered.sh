#!/bin/bash
# fsck после возвращения datanode3
set -e
cd "$(dirname "$0")/.."
mkdir -p results
{
  echo '$ hdfs dfsadmin -report | head -30'
  docker compose exec namenode hdfs dfsadmin -report | head -30
  echo
  echo '$ hdfs fsck /data/events.csv -files -blocks -locations'
  docker compose exec namenode hdfs fsck /data/events.csv -files -blocks -locations
} 2>&1 | tee results/07_fsck_recovered.txt
