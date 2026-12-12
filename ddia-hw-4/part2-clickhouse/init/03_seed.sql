-- 10 млн строк: event_time за 3 месяца (2026-09-01..2026-11-30), user_id 1..100000,
-- типы с весами 45/25/12/15/3 % (view/click/add_to_cart/purchase/refund),
-- страна 30/25/15/10/10/10 % (RU/US/DE/KZ/FR/BR), amount логнормальный, у view/click = 0.
-- Источники случайности (rand/rand64/randCanonical) обязаны быть разными:
-- одинаковые выражения ClickHouse схлопывает через CSE, и страна оказалась бы
-- жестко связана с типом события.
INSERT INTO analytics.events
SELECT
    toDateTime(toDate('2026-09-01') + (number % 91)) + ((number * 7919) % 86400),
    multiIf(bt < 45, 'view', bt < 70, 'click', bt < 82, 'add_to_cart', bt < 97, 'purchase', 'refund') AS event_type,
    (rand64() % 100000) + 1,
    multiIf(bc < 30, 'RU', bc < 55, 'US', bc < 70, 'DE', bc < 80, 'KZ', bc < 90, 'FR', 'BR'),
    if(event_type IN ('view', 'click'), toDecimal64(0, 2),
       least(round(toDecimal64(exp(randNormal(2.6, 1.2)), 2), 2), toDecimal64(9999999999.99, 2)))
FROM (SELECT number, rand() % 100 AS bt, toUInt8(randCanonical() * 100) AS bc FROM numbers(10000000));

SELECT count(), min(event_time), max(event_time), min(user_id), max(user_id) FROM analytics.events;
SELECT event_type, round(count() / 100000, 1) AS pct, round(sum(amount), 2) AS total
FROM analytics.events GROUP BY event_type ORDER BY count() DESC;
SELECT country, round(countIf(event_type = 'view') / count() * 100, 1) AS view_pct
FROM analytics.events GROUP BY country ORDER BY country;
