# HW4. Часть 2. ClickHouse

ClickHouse `24.8.14.39`, volume `clickhouse_data` на `/var/lib/clickhouse`,
порты 8123 (HTTP) и 9000 (native). Init: `init/01..03_*.sql` в `/docker-entrypoint-initdb.d`, применяются
entrypoint'ом при первом старте на пустом volume (01 схема, 02 пользователь, 03 данные). Пароль `default`
задан в compose через `CLICKHOUSE_PASSWORD`. `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT=1` нужен, чтобы `default`
мог выполнить `CREATE USER`/`CREATE QUOTA` из init-скриптов.

## Запуск

```bash
./scripts/01_start.sh     # up + init (10 млн строк, ~минута)
./scripts/02_queries.sh   # три запроса от analyst_ro, выводы в results/
./scripts/03_security.sh  # readonly/гранты/квота (потом analyst_ro заблокирован до конца часа)
./scripts/04_stop.sh      # down (данные остаются, down -v = снос)
```

## Схема

`PARTITION BY toYYYYMM(event_time)`: 3 месяца = 3 партиции, удобно удалять старые данные и отсекать
партиции по фильтру даты. `ORDER BY (event_type, event_time, user_id)`: все запросы фильтруют/группируют
по event_type, фильтр `event_type='purchase'` читает только свой диапазон кусков. `LowCardinality` для
event_type (5 значений) и country (6) дает словарное кодирование. `Decimal(12,2)` хранит деньги без
ошибок округления float.

## Пользователь

`analyst_ro`, пароль хранится sha256-хешем (`IDENTIFIED WITH sha256_hash BY '<hex>'`, пароль `analyst-ro-2026`).
Профиль: `readonly=1, max_memory_usage=2000000000, max_execution_time=30`. Права: только `SELECT ON analytics.events`.
Квота: 100 запросов в час.

## Данные

10 млн строк из `numbers(10000000)`: время равномерно за 2026-09-01..2026-11-30; user_id 1..100000;
типы через `rand()%100` с весами 45/25/12/15/3 %; страны 30/25/15/10/10/10 %; amount логнормальный
(`exp(randNormal(2.6,1.2))`, медиана ~13, p99 ~200), у view/click = 0.

Для типа и страны взяты разные функции (`rand`/`randCanonical`), иначе ClickHouse схлопывает одинаковые
выражения (CSE) и страна получается жестко связана с типом. Проверка в конце `03_seed.sql`: доля view
в каждой стране ~45 %.

## Запросы (scripts/02_queries.sh)

1. События по `event_type` и `toStartOfHour(event_time)`: 10 923 строки (5 типов × 2 184 часа), 0.2 с.
   Полный вывод в `results/01_events_by_hour.txt`.

![запрос 1](screenshots/01_events_by_hour.png)

1. Топ-10 пользователей по сумме amount среди purchase, 0.2 с (`results/02_top_users.txt`):

![запрос 2](screenshots/02_top_users.png)

1. `quantiles(0.5, 0.9, 0.99)(amount)` по странам, 0.05 с (`results/03_quantiles_by_country.txt`):

![запрос 3](screenshots/03_quantiles_by_country.png)

p50 = 0 везде, потому что 70 % строк это view/click с amount = 0 и медиана попадает на нули.
p90/p99 показывает хвост логнормального распределения. По странам распределение одинаковое
(так генерилось), разброс это шум.

## Проверки (scripts/03_security.sh)

SELECT работает; INSERT, DROP TABLE и чтение `system.users` от `analyst_ro` падают с `ACCESS_DENIED`
(497). Квота: скрипт шлет запросы, пока сервер не откажет (`Quota for user 'analyst_ro' ... queries = 101/100 (QUOTA_EXCEEDED)`).
Нюанс: счетчик учитывает только запросы, читающие таблицы (`SELECT 1` не считается), поэтому в демо
используется `SELECT ... FROM events LIMIT 1`. Полный вывод в `results/04_security_and_quota.txt`.

![проверки](screenshots/04_security_and_quota.png)
