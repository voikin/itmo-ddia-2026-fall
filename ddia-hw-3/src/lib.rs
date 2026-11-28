use anyhow::Result;
use rdkafka::{
    ClientConfig, ClientContext,
    error::KafkaResult,
    message::OwnedHeaders,
    producer::{BaseRecord, DeliveryResult, ProducerContext, ThreadedProducer},
};
use rusqlite::{Connection, ErrorCode};
use serde::{Deserialize, Serialize};
use signal_hook::{
    consts::{SIGINT, SIGTERM},
    flag,
};
use std::{
    path::Path,
    sync::{Arc, atomic::AtomicBool, mpsc},
    thread,
    time::Duration,
};

pub const BROKERS: &str = "b1:9092,b2:9092,b3:9092";

#[derive(Serialize, Deserialize)]
pub struct Event {
    pub event_id: String,
    pub user_id: String,
    pub seq: i64,
    pub r#type: EventType,
    pub produced_at: String,
    pub payload: Payload,
}
#[derive(Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EventType {
    PageView,
    AddToCart,
    Purchase,
}
#[derive(Serialize, Deserialize)]
pub struct Payload {
    pub poison: bool,
}

pub fn stop_flag() -> Result<Arc<AtomicBool>> {
    let stop = Arc::new(AtomicBool::new(false));
    for signal in [SIGTERM, SIGINT] {
        flag::register(signal, stop.clone())?;
    }
    Ok(stop)
}

pub fn database(name: &str, schema: &str) -> Result<Connection> {
    let conn = Connection::open(Path::new("/data").join(name))?;
    conn.busy_timeout(Duration::from_secs(30))?;
    for attempt in 0..30 {
        match conn.pragma_update(None, "journal_mode", "WAL") {
            Ok(()) => break,
            Err(e) if attempt < 29 && e.sqlite_error_code() == Some(ErrorCode::DatabaseBusy) => {
                thread::sleep(Duration::from_millis(100))
            }
            Err(e) => return Err(e.into()),
        }
    }
    conn.execute_batch(schema)?;
    Ok(conn)
}

struct Delivery;
impl ClientContext for Delivery {}
impl ProducerContext for Delivery {
    type DeliveryOpaque = Box<mpsc::Sender<KafkaResult<()>>>;
    fn delivery(&self, result: &DeliveryResult<'_>, sender: Self::DeliveryOpaque) {
        let _ = sender.send(result.as_ref().map(|_| ()).map_err(|(err, _)| err.clone()));
    }
}

pub struct Publisher(ThreadedProducer<Delivery>);
impl Publisher {
    pub fn new() -> Result<Self> {
        Ok(Self(
            ClientConfig::new()
                .set("bootstrap.servers", BROKERS)
                .set("acks", "all")
                .set("enable.idempotence", "true")
                .set("linger.ms", "0")
                .set("sticky.partitioning.linger.ms", "0")
                .set("message.timeout.ms", "120000")
                .create_with_context(Delivery)?,
        ))
    }

    pub fn send(
        &self,
        topic: &str,
        key: Option<&[u8]>,
        body: &[u8],
        headers: Option<OwnedHeaders>,
    ) -> Result<()> {
        let (sender, receipt) = mpsc::channel();
        let mut record = BaseRecord::with_opaque_to(topic, Box::new(sender)).payload(body);
        record.key = key;
        record.headers = headers;
        self.0.send(record).map_err(|(error, _)| error)?;
        receipt.recv()??;
        Ok(())
    }
}
