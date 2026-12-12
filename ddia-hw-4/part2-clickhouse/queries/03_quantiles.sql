SELECT country,
       round(quantiles(0.5, 0.9, 0.99)(amount)[1], 2) AS p50,
       round(quantiles(0.5, 0.9, 0.99)(amount)[2], 2) AS p90,
       round(quantiles(0.5, 0.9, 0.99)(amount)[3], 2) AS p99
FROM analytics.events
GROUP BY country
ORDER BY p99 DESC;
