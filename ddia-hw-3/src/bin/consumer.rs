use anyhow::{Context, Result};
use ddia_events::{BROKERS, Event, Publisher, database, stop_flag};
use rdkafka::{
    ClientConfig, ClientContext, Message, Offset, TopicPartitionList,
    consumer::{BaseConsumer, CommitMode, Consumer, ConsumerContext, Rebalance},
    message::{BorrowedMessage, Header, OwnedHeaders},
};
use rusqlite::{Connection, params};
use std::{
    collections::HashSet,
    env,
    sync::{Mutex, atomic::Ordering},
    thread,
    time::Duration,
};

#[derive(Default)]
struct Group {
    first: Mutex<HashSet<i32>>,
    pending: Mutex<Option<TopicPartitionList>>,
}
impl ClientContext for Group {}
impl Group {
    fn commit(&self, consumer: &BaseConsumer<Self>) -> Result<()> {
        let mut pending = self.pending.lock().unwrap();
        if let Some(offsets) = pending.as_ref() {
            consumer.commit(offsets, CommitMode::Sync)?;
            *pending = None;
        }
        Ok(())
    }
}
impl ConsumerContext for Group {
    fn pre_rebalance(&self, consumer: &BaseConsumer<Self>, rebalance: &Rebalance<'_>) {
        match rebalance {
            Rebalance::Assign(parts) => {
                let ids: Vec<_> = parts.elements().iter().map(|p| p.partition()).collect();
                println!("assign {ids:?}");
                self.first.lock().unwrap().extend(ids);
            }
            Rebalance::Revoke(parts) => {
                if !consumer.assignment_lost() {
                    if let Err(e) = self.commit(consumer) {
                        eprintln!("revoke commit failed: {e}");
                    }
                }
                self.pending.lock().unwrap().take();
                self.first.lock().unwrap().clear();
                println!(
                    "revoke {:?}",
                    parts
                        .elements()
                        .iter()
                        .map(|p| p.partition())
                        .collect::<Vec<_>>()
                );
            }
            Rebalance::Error(e) => eprintln!("rebalance: {e}"),
        }
    }
}

fn process(
    db: &mut Connection,
    pod: &str,
    msg: &BorrowedMessage,
    dlt: &Publisher,
    delay: Duration,
) -> Result<()> {
    let body = msg.payload().context("empty payload")?;
    let event: Event = serde_json::from_slice(body)?;
    let partition = msg.partition();
    let offset = msg.offset();
    for attempt in 1..=3 {
        thread::sleep(delay);
        if event.payload.poison {
            eprintln!("poison partition={partition} offset={offset} attempt={attempt}");
            continue;
        }
        let tx = db.transaction()?;
        let inserted = tx.execute(
            "INSERT INTO processed(event_id,user_id,seq,pod,topic,partition_id,offset_id)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(event_id) DO NOTHING",
            params![
                event.event_id,
                event.user_id,
                event.seq,
                pod,
                msg.topic(),
                partition,
                offset
            ],
        )?;
        if inserted == 0 {
            tx.execute(
                "UPDATE counters SET value=value+1 WHERE name='duplicates'",
                [],
            )?;
        }
        tx.commit()?;
        if inserted == 0 {
            println!("duplicate partition={partition} offset={offset}");
        }
        return Ok(());
    }
    let mut headers = OwnedHeaders::new();
    for (key, value) in [
        ("reason", "payload.poison=true"),
        ("source-topic", msg.topic()),
        ("source-partition", &partition.to_string()),
        ("source-offset", &offset.to_string()),
    ] {
        headers = headers.insert(Header {
            key,
            value: Some(value),
        });
    }
    dlt.send("events.dlt", msg.key(), body, Some(headers))
}

fn main() -> Result<()> {
    let stop = stop_flag()?;
    let pod = env::var("POD")?;
    let delay = Duration::from_millis(env::var("PROCESSING_DELAY_MS")?.parse()?);
    let commit_delay = Duration::from_millis(env::var("COMMIT_DELAY_MS")?.parse()?);
    let mut db = database("sink.db", include_str!("../../sink.sql"))?;
    let consumer: BaseConsumer<Group> = ClientConfig::new()
        .set("bootstrap.servers", BROKERS)
        .set("group.id", "events-processor")
        .set("client.id", format!("c{pod}"))
        .set("session.timeout.ms", "6000")
        .set("enable.auto.commit", "false")
        .set("enable.auto.offset.store", "false")
        .set("auto.offset.reset", "earliest")
        .create_with_context(Group::default())?;
    let dlt = Publisher::new()?;
    consumer.subscribe(&["events"])?;
    let group = consumer.context();
    while !stop.load(Ordering::Relaxed) {
        let msg = match consumer.poll(Duration::from_millis(250)) {
            None => continue,
            Some(Err(e)) => {
                eprintln!("poll: {e}");
                continue;
            }
            Some(Ok(msg)) => msg,
        };
        if group.first.lock().unwrap().remove(&msg.partition()) {
            println!(
                "resume partition={} offset={}",
                msg.partition(),
                msg.offset()
            );
        }
        process(&mut db, &pod, &msg, &dlt, delay)?;
        let mut offsets = TopicPartitionList::new();
        offsets.add_partition_offset(
            msg.topic(),
            msg.partition(),
            Offset::Offset(msg.offset() + 1),
        )?;
        *group.pending.lock().unwrap() = Some(offsets);
        thread::sleep(commit_delay);
        group.commit(&consumer)?;
    }
    Ok(())
}
