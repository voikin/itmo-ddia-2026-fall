# HW4. Часть 3. Redis

Redis `7.2.7-alpine`, volume `redis_data` на `/data`, порт 6379. Конфиг монтируется из `redis.conf`:
AOF (`appendonly yes`, `appendfsync everysec`, RDB off), `maxmemory 256mb`, `maxmemory-policy noeviction`.
Сценарий - распределенная блокировка на `SET NX PX`. Нагрузку гоняет контейнер `bench`
(`python:3.12-alpine`, `docker compose --profile tools run --rm bench`), клиент написан на чистых
сокетах (`scripts/resp.py`), без зависимостей.

## Запуск

```bash
./scripts/01_start.sh               # up + CONFIG GET
./scripts/02_lock_demo.sh           # семантика лока по шагам
./scripts/03_bench.sh               # нагрузка + INFO commandstats
./scripts/04_monitor_under_load.sh  # MONITOR + INFO stats во время нагрузки
./scripts/05_eviction_demo.sh       # noeviction при заполнении maxmemory
./scripts/06_restart_check.sh       # AOF переживает рестарт
./scripts/07_stop.sh                # down (данные остаются)
```

## Конфигурация

AOF с fsync раз в секунду: теряется максимум 1 с записей, деградации почти нет; RDB off, AOF
восстанавливает состояние полнее. `noeviction`, потому что лок - не кэш: allkeys-lru и подобные
при заполнении памяти молча удаляют ключи. Вытеснится активный лок, второй клиент захватит его
по NX, и в критической секции окажутся двое, без единой ошибки. С noeviction запись при нехватке
памяти падает с явным OOM, а взятые локи и чтение работают. Память не течет: ключи лока сами
исчезают по PX.

## Блокировка

Захват: `SET lock:N <token> NX PX 5000`. NX - только если свободно, PX - защита от зависшего
владельца, случайный токен - для безопасного снятия. Снятие атомарным Lua:

```
EVAL "if redis.call('get', KEYS[1]) == ARGV[1] then
        return redis.call('del', KEYS[1])
      else return 0 end" 1 lock:N <token>
```

Двумя командами GET+DEL нельзя: между ними лок может истечь, перейти другому, и DEL уберет
уже чужой. `02_lock_demo.sh` прогоняет это по шагам (`SET` -> OK/nil, `TTL`, `EVAL` с чужим и
своим токеном, `EXISTS`, ожидание PX), полный вывод в `results/01_lock_demo.txt`: A захватывает
лок (OK), B получает nil, чужим токеном снять не выходит (0), своим - 1, по PX лок исчезает сам.

![демо блокировки](screenshots/00_lock_demo.png)

## Нагрузка (scripts/03_bench.sh)

8 воркеров (потоки, по соединению на каждого) конкурируют за 8 ресурсов, 500 циклов на воркера,
каждый цикл - четыре команды:

```
SET lock:N <token> NX PX 5000        -- захват (nil = занято, ретрай через 5 мс)
EVAL <enter> 2 gauge:N viol:N        -- вход в секцию: INCR gauge:N, при gauge:N > 1 -> INCR viol:N
INCR cs:N                            -- полезная работа в секции (15 мс)
EVAL <release> 2 lock:N gauge:N <token>  -- снятие: токен совпал -> DEL lock:N, всегда DECR gauge:N
```

Число одновременных владельцев считает сам Redis: `viol:N` инкрементируется только если
`gauge:N` стал больше 1. Итог: 12412 попыток SET NX (775/с), 4000 захватов, 8412 отказов
(67.8%, лок занят другим воркером), 4000 критических секций, release 4000 успешных и
0 просроченных, нарушений взаимоисключения 0, латентности acquire/release p50 0.14 мс,
p99 0.70 мс. commandstats: set 12415, eval 8002, incr 8000, decr 4000
(incr/decr внутри EVAL тоже считаются). Полный вывод в `results/02_bench.txt`.

![итоги нагрузки](screenshots/01_bench.png)

## Под нагрузкой (scripts/04_monitor_under_load.sh)

Скрипт запускает короткий бенч (250 циклов на воркера) и, пока он идет, снимает `redis-cli INFO stats`
и пишет лог `redis-cli monitor` в файл (в терминал MONITOR выводится фрагментом после завершения).
`instantaneous_ops_per_sec:2620` - моментальная скорость обработки команд во время бенча,
`total_commands_processed` - накопленный счетчик (`results/04_info_stats_under_load.txt`).

![INFO stats под нагрузкой](screenshots/03_info_stats.png)

В логе MONITOR (20 086 команд за ~10 с) 8 соединений шлют
`"SET" "lock:N" "<token>" "NX" "PX" "5000"`, затем `"EVAL"` входа в критическую секцию,
строки `[0 lua] "incr" "gauge:N"` - команды, выполненные внутри EVAL
(`results/03_monitor_during_load.txt`, фрагмент голова+хвост).

![MONITOR под нагрузкой](screenshots/02_monitor.png)

## noeviction (scripts/05_eviction_demo.sh)

`SET big:N <4 МиБ>` в цикле: после 49 ключей (196 МиБ данных плюс буферы соединений)
used_memory 307M превышает maxmemory, следующий SET падает с
`OOM command not allowed when used memory > 'maxmemory'`. При этом `GET big:0` возвращает
4194304 байт и `SET ... NX PX` проходит - данные и активные локи не вытеснены,
`DEL big:*` освобождает память (used падает до 62M, остальное аллокатор возвращает ОС
не сразу), запись возвращается. Проверки конфига - `CONFIG GET maxmemory
maxmemory-policy`, памяти - `INFO memory`. Полный вывод в `results/05_eviction_noeviction.txt`.

![noeviction и OOM](screenshots/04_eviction.png)

## AOF (scripts/06_restart_check.sh)

`SET hw4:aof-test before-restart` -> `docker compose restart redis` -> `GET hw4:aof-test`
возвращает записанное до рестарта: Redis восстановил состояние, проиграв AOF (`rdb_last_load_keys_loaded:52`,
`aof_enabled:1`, `aof_last_write_status:ok`; в `/data/appendonlydir` базовый файл 1.6M и
инкрементальный лог 52M). Полный вывод в `results/06_persistence_after_restart.txt`.

![AOF после рестарта](screenshots/05_restart.png)
