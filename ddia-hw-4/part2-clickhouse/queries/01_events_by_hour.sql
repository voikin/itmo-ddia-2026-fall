SELECT event_type, toStartOfHour(event_time) AS hour, count() AS events
FROM analytics.events
GROUP BY event_type, hour
ORDER BY event_type, hour;
