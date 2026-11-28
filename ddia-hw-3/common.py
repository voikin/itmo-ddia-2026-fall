import sqlite3
from pathlib import Path

BOOT = "b1:9092,b2:9092,b3:9092"


def database(name, schema):
    db = sqlite3.connect(Path("/data") / name, timeout=30)
    db.executescript(Path(__file__).with_name(schema).read_text())
    return db


def sink():
    return database("sink.db", "sink.sql")


def ledger(pod):
    return database(f"producer-{pod}.db", "ledger.sql")
