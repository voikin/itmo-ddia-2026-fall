CREATE TABLE IF NOT EXISTS generated (
user_id TEXT, seq INTEGER, body TEXT NOT NULL, sent INTEGER DEFAULT 0,
PRIMARY KEY(user_id, seq));
