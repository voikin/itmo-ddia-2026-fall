use anyhow::{Result, bail, ensure};
use chrono::Utc;
use ddia_events::{Event, EventType, Payload, Publisher, database, stop_flag};
use rand::Rng;
use rusqlite::{Connection, OptionalExtension, params};
use std::{
    env,
    sync::atomic::Ordering,
    thread,
    time::{Duration, Instant},
};
use uuid::Uuid;

fn next_event(db: &mut Connection, pod: &str) -> Result<(String, i64, String)> {
    let tx = db.transaction()?;
    let pending = tx
        .query_row(
            "SELECT user_id, seq, body FROM generated WHERE sent=0 LIMIT 1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .optional()?;
    if let Some(event) = pending {
        return Ok(event);
    }
    let mut rng = rand::thread_rng();
    let user = format!("{pod}-{}", rng.gen_range(0..4));
    let seq = tx.query_row(
        "SELECT coalesce(max(seq),0)+1 FROM generated WHERE user_id=?1",
        [&user],
        |row| row.get(0),
    )?;
    let event = Event {
        event_id: Uuid::new_v4().to_string(),
        user_id: user.clone(),
        seq,
        r#type: match rng.gen_range(0..3) {
            0 => EventType::PageView,
            1 => EventType::AddToCart,
            _ => EventType::Purchase,
        },
        produced_at: Utc::now().to_rfc3339(),
        payload: Payload {
            poison: rng.gen_bool(0.02),
        },
    };
    let body = serde_json::to_string(&event)?;
    tx.execute(
        "INSERT INTO generated(user_id,seq,body) VALUES(?1,?2,?3)",
        params![user, seq, body],
    )?;
    tx.commit()?;
    Ok((user, seq, body))
}

fn main() -> Result<()> {
    let stop = stop_flag()?;
    let pod = env::var("POD")?;
    let keyed = match env::var("KEY_MODE")?.as_str() {
        "user_id" => true,
        "none" => false,
        _ => bail!("expected KEY_MODE=user_id|none"),
    };
    let rate: f64 = env::var("RATE")?.parse()?;
    ensure!(
        rate.is_finite() && rate > 0.0,
        "expected positive finite RATE"
    );
    let interval = Duration::try_from_secs_f64(1.0 / rate)?;
    let mut db = database(
        &format!("producer-{pod}.db"),
        include_str!("../../ledger.sql"),
    )?;
    let producer = Publisher::new()?;
    while !stop.load(Ordering::Relaxed) {
        let start = Instant::now();
        let (user, seq, body) = next_event(&mut db, &pod)?;
        if let Err(e) = producer.send(
            "events",
            keyed.then_some(user.as_bytes()),
            body.as_bytes(),
            None,
        ) {
            eprintln!("send failed user={user} seq={seq}: {e}");
            thread::sleep(Duration::from_millis(500));
            continue;
        }
        db.execute(
            "UPDATE generated SET sent=1 WHERE user_id=?1 AND seq=?2",
            params![user, seq],
        )?;
        while !stop.load(Ordering::Relaxed) && start.elapsed() < interval {
            thread::sleep(
                interval
                    .saturating_sub(start.elapsed())
                    .min(Duration::from_millis(100)),
            );
        }
    }
    Ok(())
}
