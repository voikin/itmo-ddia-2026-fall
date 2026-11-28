import json
import os
import sys
import time
import uuid
from collections import defaultdict
from datetime import datetime

from confluent_kafka import Consumer, KafkaException, TopicPartition

from common import BOOT, ledger, sink


def dead_letters():
    client = Consumer({"bootstrap.servers": BOOT, "group.id": str(uuid.uuid4()),
                       "enable.auto.commit": False})
    try:
        topic = "events.dlt"
        metadata = client.list_topics(topic, timeout=10).topics[topic]
        if metadata.error:
            raise KafkaException(metadata.error)
        for partition in sorted(metadata.partitions):
            tp = TopicPartition(topic, partition)
            low, high = client.get_watermark_offsets(tp, timeout=10)
            client.assign([TopicPartition(topic, partition, low)])
            pos = low
            deadline = time.monotonic() + 30
            while pos < high:
                msg = client.poll(1)
                if msg is None:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"DLT partition {partition} at {pos}/{high}")
                    continue
                if msg.error():
                    raise KafkaException(msg.error())
                deadline = time.monotonic() + 30
                yield json.loads(msg.value()), dict(msg.headers() or [])
                pos = msg.offset() + 1
    finally:
        client.close()


def main():
    print(os.environ["GITHUB_LOGIN"], datetime.now().astimezone().isoformat(timespec="seconds"), flush=True)
    expected = {}
    pending = 0
    for pod in range(1, 4):
        for body, sent in ledger(pod).execute("SELECT body,sent FROM generated"):
            e = json.loads(body)
            expected[e["event_id"]] = (e["user_id"], e["seq"], e["payload"]["poison"])
            pending += not sent
    db = sink()
    db.execute("BEGIN")
    rows = db.execute("SELECT event_id,user_id,seq FROM processed ORDER BY written").fetchall()
    duplicates = db.execute("SELECT value FROM counters WHERE name='duplicates'").fetchone()[0]
    seen = set()
    maximum = defaultdict(int)
    sequences = defaultdict(set)
    invalid = late = 0
    for eid, user, seq in rows:
        invalid += expected.get(eid) != (user, seq, False)
        late += seq < maximum[user]
        maximum[user] = max(seq, maximum[user])
        sequences[user].add(seq)
        seen.add(eid)
    dead = set()
    for e, headers in dead_letters():
        eid, user, seq = e["event_id"], e["user_id"], e["seq"]
        invalid += expected.get(eid) != (user, seq, True) or not e["payload"]["poison"]
        invalid += (headers.get("source-topic") != b"events" or not headers.get("reason") or
                    not headers.get("source-partition", b"").isdigit() or
                    not headers.get("source-offset", b"").isdigit())
        dead.add(eid)
        sequences[user].add(seq)
    ends = defaultdict(int)
    for user, seq, _ in expected.values():
        ends[user] = max(ends[user], seq)
    gaps = 0
    for user, end in sorted(ends.items()):
        missing = sorted(set(range(1, end + 1)) - sequences[user])
        gaps += len(missing)
        print(f"{user} seq=1..{end} gaps={len(missing)}", missing[:10] if missing else "")
    missing_ids = len(expected.keys() - (seen | dead))
    print(f"generated={len(expected)} sink={len(rows)} dlt_unique={len(dead)} pending={pending}")
    print(f"gaps={gaps} missing_ids={missing_ids} invalid={invalid} duplicates={duplicates} order_violations={late}")
    return int(bool(not expected or pending or gaps or missing_ids or invalid))


if __name__ == "__main__":
    sys.exit(main())
