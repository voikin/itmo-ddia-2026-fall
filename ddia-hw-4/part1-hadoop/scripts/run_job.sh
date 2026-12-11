#!/bin/bash
# run_job.sh <label> <yes|no>  (yes = с combiner)
set -e

LABEL="${1:-job}"
USE_COMBINER="${2:-yes}"
INPUT=/data/events.csv
OUT=/data/out_${LABEL}
STREAMING_JAR=$(ls /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-*.jar)

for i in $(seq 60); do
  hdfs dfs -test -e "$INPUT" && break
  sleep 5
done
hdfs dfs -test -e "$INPUT" || { echo "$INPUT not found" >&2; exit 1; }

hdfs dfs -rm -r -f "$OUT" >/dev/null 2>&1 || true

COMBINER_ARG=""
[ "$USE_COMBINER" = "yes" ] && COMBINER_ARG="-combiner reducer.py"

hadoop jar "$STREAMING_JAR" \
  -D mapreduce.job.name="events_by_type_${LABEL}" \
  -files /opt/mr/mapper.py,/opt/mr/reducer.py \
  -mapper mapper.py -reducer reducer.py $COMBINER_ARG \
  -input "$INPUT" -output "$OUT" -numReduceTasks 1

echo "=== result $LABEL ==="
hdfs dfs -cat "${OUT}/part-"*
