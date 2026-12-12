#!/usr/bin/env python3
# noeviction: заполняем maxmemory значениями по 4 МиБ и смотрим, что будет.
from resp import Redis, RedisError

SIZE = 4 * 1024 * 1024


def mem(r):
    d = {}
    for line in r.command("INFO", "memory").decode().splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            d[k] = v.strip()
    return d


r = Redis()
flat = r.command("CONFIG", "GET", "maxmemory", "maxmemory-policy")
cfg = {flat[i].decode(): flat[i + 1].decode() for i in range(0, len(flat), 2)}
print("maxmemory=%s, policy=%s, used=%s"
      % (cfg["maxmemory"], cfg["maxmemory-policy"], mem(r)["used_memory_human"]))

val = "x" * SIZE
n, oom = 0, None
while n < 1000:
    try:
        r.command("SET", "big:%d" % n, val)
        n += 1
    except RedisError as e:
        oom = str(e)
        break

print("записано %d ключей по 4 МиБ, used=%s, dbsize=%d"
      % (n, mem(r)["used_memory_human"], r.command("DBSIZE")))
if oom:
    print("дальше SET отклонен:\n  %s" % oom)

got = r.command("GET", "big:0")
print("GET big:0 -> %d байт (чтение работает)" % (len(got) if got else 0))
print("SET ... NX PX -> %r (локи работают)"
      % r.command("SET", "demo:oom", "t", "NX", "PX", 5000))
r.command("DEL", "demo:oom")

keys = r.command("KEYS", "big:*") or []
r.command("DEL", *keys)
print("после DEL big:* (%d ключей): SET -> %r, used=%s"
      % (len(keys), r.command("SET", "after", "ok"), mem(r)["used_memory_human"]))
r.command("DEL", "after")
