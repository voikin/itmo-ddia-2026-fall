SELECT user_id, count() AS purchases, round(sum(amount), 2) AS total_amount
FROM analytics.events
WHERE event_type = 'purchase'
GROUP BY user_id
ORDER BY total_amount DESC
LIMIT 10;
