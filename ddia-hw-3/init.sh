set -eu
for topic in events events.dlt; do
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server b1:9092 --create --if-not-exists --topic "$topic" --partitions 3 --replication-factor 3 --config min.insync.replicas=2
done
