-- analyst_ro / analyst-ro-2026, пароль хранится только хешем
CREATE SETTINGS PROFILE analyst_profile
    SETTINGS readonly = 1, max_memory_usage = 2000000000, max_execution_time = 30;

CREATE USER analyst_ro
    IDENTIFIED WITH sha256_hash BY '9b7d86288ddacada6ca4fadb7c4c4e21b370048526668eb0380180c5aec45d6c'
    SETTINGS PROFILE analyst_profile;

GRANT SELECT ON analytics.events TO analyst_ro;

CREATE QUOTA analyst_hourly_quota FOR INTERVAL 1 HOUR MAX queries = 100 TO analyst_ro;
