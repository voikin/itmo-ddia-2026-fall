#!/usr/bin/env python3
# Нагрузка: W воркеров конкурируют за R ресурсов. Цикл: захват SET NX PX (с ретраями),
# критическая секция (EVAL: INCR gauge:N, при gauge > 1 пишется viol:N),
# пауза hold_ms, снятие EVAL (токен + DEL, атомарно). viol:N == 0 значит, что двух
# владельцев одновременно не было.
import argparse
import random
import secrets
import threading
import time

from resp import Redis

ENTER = """
local n = redis.call('incr', KEYS[1])
if n > 1 then
    return redis.call('incr', KEYS[2])
end
return 0
"""

RELEASE = """
local owned = 0
if redis.call('get', KEYS[1]) == ARGV[1] then
    redis.call('del', KEYS[1])
    owned = 1
end
redis.call('decr', KEYS[2])
return owned
"""


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.attempts = 0
        self.acquired = 0
        self.rejected = 0
        self.released_ok = 0
        self.released_lost = 0
        self.acq_lat = []
        self.rel_lat = []

    def snapshot(self):
        with self.lock:
            return time.monotonic() - self.start, self.attempts, self.acquired, self.rejected


def pct(v, p):
    if not v:
        return 0.0
    return v[min(len(v) - 1, int(round(p / 100.0 * (len(v) - 1))))]


def cleanup(r):
    for pattern in ("lock:*", "gauge:*", "viol:*", "cs:*"):
        keys = r.command("KEYS", pattern) or []
        if keys:
            r.command("DEL", *keys)


def worker(idx, args, stats):
    r = Redis(args.host, args.port)
    rng = random.Random(idx * 7919 + 13)
    lat_a, lat_r = [], []
    try:
        for _ in range(args.cycles):
            res = rng.randrange(args.resources)
            key = "lock:%d" % res
            token = secrets.token_hex(8)

            while True:
                t0 = time.perf_counter()
                ok = r.command("SET", key, token, "NX", "PX", args.ttl_ms)
                lat_a.append((time.perf_counter() - t0) * 1000.0)
                with stats.lock:
                    stats.attempts += 1
                if ok == "OK":
                    with stats.lock:
                        stats.acquired += 1
                    break
                with stats.lock:
                    stats.rejected += 1
                time.sleep(args.retry_ms / 1000.0)

            r.command("EVAL", ENTER, 2, "gauge:%d" % res, "viol:%d" % res)
            time.sleep(rng.uniform(0.5, 1.5) * args.hold_ms / 1000.0)
            r.command("INCR", "cs:%d" % res)

            t0 = time.perf_counter()
            owned = int(r.command("EVAL", RELEASE, 2, key, "gauge:%d" % res, token))
            lat_r.append((time.perf_counter() - t0) * 1000.0)
            with stats.lock:
                if owned:
                    stats.released_ok += 1
                else:
                    stats.released_lost += 1
    finally:
        r.close()
        with stats.lock:
            stats.acq_lat.extend(lat_a)
            stats.rel_lat.extend(lat_r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="redis")
    ap.add_argument("--port", type=int, default=6379)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--resources", type=int, default=8)
    ap.add_argument("--cycles", type=int, default=500)
    ap.add_argument("--hold-ms", type=int, default=15)
    ap.add_argument("--ttl-ms", type=int, default=5000)
    ap.add_argument("--retry-ms", type=int, default=5)
    args = ap.parse_args()

    control = Redis(args.host, args.port)
    cleanup(control)
    print("нагрузка: %d воркеров x %d ресурсов x %d циклов, hold=%d мс, ttl=%d мс, retry=%d мс"
          % (args.workers, args.resources, args.cycles, args.hold_ms, args.ttl_ms, args.retry_ms))

    stats = Stats()
    threads = [threading.Thread(target=worker, args=(i, args, stats))
               for i in range(args.workers)]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(2.0)
        elapsed, att, acq, rej = stats.snapshot()
        print("t=%5.1fs  attempts=%6d  acquired=%6d  rejected=%6d  (%5.0f/s)"
              % (elapsed, att, acq, rej, att / elapsed if elapsed else 0))
    for t in threads:
        t.join()

    elapsed = time.monotonic() - stats.start
    acq, rel = sorted(stats.acq_lat), sorted(stats.rel_lat)
    viol = sum(int(control.command("GET", "viol:%d" % i) or 0) for i in range(args.resources))
    cs = [int(control.command("GET", "cs:%d" % i) or 0) for i in range(args.resources)]
    locks_left = len(control.command("KEYS", "lock:*") or [])

    print("""
===== итоги =====
время:                          %.1f c
попыток захвата (SET NX PX):    %d (%.0f/с)
  захвачено / отказов (nil):    %d / %d (%.1f%%)
критических секций:             %d   cs по ресурсам: %s
release: ок / просрочено (PX):  %d / %d
нарушений взаимоисключения:     %d   (viol:*)
остаточных lock:* ключей:       %d
acquire латентность:  p50=%.2f p95=%.2f p99=%.2f max=%.2f мс
release латентность:   p50=%.2f p95=%.2f p99=%.2f max=%.2f мс
команд: ~%d (SET=%d, EVAL=%d, INCR=%d)
=================""" % (
        elapsed,
        stats.attempts, stats.attempts / elapsed,
        stats.acquired, stats.rejected, 100.0 * stats.rejected / max(1, stats.attempts),
        sum(cs), cs,
        stats.released_ok, stats.released_lost,
        viol,
        locks_left,
        pct(acq, 50), pct(acq, 95), pct(acq, 99), pct(acq, 100),
        pct(rel, 50), pct(rel, 95), pct(rel, 99), pct(rel, 100),
        stats.attempts + 3 * stats.acquired, stats.attempts, 2 * stats.acquired, stats.acquired,
    ))
    control.close()


if __name__ == "__main__":
    main()
