#!/bin/bash
# init: дождаться кластера, создать каталоги, сгенерить csv и залить в hdfs
set -e

hdfs dfsadmin -safemode wait

for i in $(seq 60); do
  LIVE=$(hdfs dfsadmin -report | sed -n 's/^Live datanodes (\([0-9]*\)):/\1/p')
  [ "${LIVE:-0}" = "3" ] && break
  sleep 5
done
[ "${LIVE:-0}" = "3" ] || { echo "expected 3 live datanodes, got ${LIVE:-0}" >&2; exit 1; }

hdfs dfs -mkdir -p /data /user/root /tmp

if hdfs dfs -test -e /data/events.csv; then
  echo "/data/events.csv already exists, skip"
else
  python /opt/scripts/generate_events.py /tmp/events.csv
  hdfs dfs -put /tmp/events.csv /data/events.csv
  rm -f /tmp/events.csv
fi

hdfs dfs -ls -h /data
