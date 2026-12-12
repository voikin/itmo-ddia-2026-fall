#!/usr/bin/env python3
# Семантика блокировки: NX (взаимоисключение), токен (чужой лок не снять), PX (нет дедлока).
import secrets
import time

from resp import Redis

RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
else
    return 0
end
"""

r = Redis()
key, ta, tb = "demo:lock", secrets.token_hex(4), secrets.token_hex(4)
r.command("DEL", key)


def step(n, comment, *cmd):
    shown = " ".join("<release>" if "\n" in str(c) else str(c) for c in cmd)
    if len(shown) > 52:
        shown = shown[:49] + "..."
    print("%d. %-52s -> %r   (%s)" % (n, shown, r.command(*cmd), comment))


step(1, "A захватил", "SET", key, ta, "NX", "PX", 3000)
step(2, "B не смог, лок занят", "SET", key, tb, "NX", "PX", 3000)
step(3, "истечет сам", "TTL", key)
step(4, "B снимает чужой, не вышло", "EVAL", RELEASE, 1, key, tb)
step(5, "лок жив", "EXISTS", key)
step(6, "A снимает своим токеном", "EVAL", RELEASE, 1, key, ta)
step(7, "лок снят", "EXISTS", key)
step(8, "B захватил освободившийся", "SET", key, tb, "NX", "PX", 2000)
print("9. владелец завис, ждем истечения PX (2.3 с)...")
time.sleep(2.3)
step(9, "истек по PX", "EXISTS", key)
