#!/bin/bash
# чтение и задача при упавшем datanode3
set -e
cd "$(dirname "$0")/.."
mkdir -p results
{
  echo '$ hdfs dfs -cat /data/events.csv | wc -l'
  docker compose exec namenode sh -c 'hdfs dfs -cat /data/events.csv | wc -l'
} 2>&1 | tee results/05_read_while_datanode_down.txt

docker compose --profile jobs run --rm mr-job \
  bash /opt/scripts/run_job.sh degraded yes 2>&1 | tee results/06_job_while_datanode_down.txt
