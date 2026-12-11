#!/usr/bin/env python
# генератор events.csv, ~220mb, сид зафиксирован
import calendar
import random
import sys
import time

TARGET_BYTES = 220 * 1024 * 1024
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/events.csv"

random.seed(20261211)

TYPES = (
    ("view", 0.45),
    ("click", 0.25),
    ("add_to_cart", 0.12),
    ("purchase", 0.15),
    ("refund", 0.03),
)
CUM_WEIGHTS = []
_acc = 0.0
for _t, _w in TYPES:
    _acc += _w
    CUM_WEIGHTS.append(_acc)

BASE_TS = calendar.timegm(time.strptime("2026-09-01T00:00:00", "%Y-%m-%dT%H:%M:%S"))
SPAN = 91 * 24 * 3600.0  # три месяца


def pick_type():
    r = random.random()
    for (t, _w), cum in zip(TYPES, CUM_WEIGHTS):
        if r <= cum:
            return t
    return TYPES[-1][0]


def ts():
    return time.strftime("%Y-%m-%dT%H:%M:%S",
                         time.gmtime(BASE_TS + random.uniform(0, SPAN)))


def amount_for(t):
    if t in ("view", "click"):
        return "0.00"
    mu_sigma = {"add_to_cart": (2.0, 0.8), "purchase": (3.5, 1.1)}.get(t, (3.2, 1.0))
    return "%.2f" % min(random.lognormvariate(*mu_sigma), 9999.99)


def corrupt(parts):
    # разные виды битых строк, для счетчика в mapper'е
    kind = random.randint(0, 6)
    if kind == 0:
        return ",".join(parts[:-1])
    if kind == 1:
        return ",".join(parts + ["extra"])
    if kind == 2:
        return ",".join([parts[0], "abc"] + parts[2:])
    if kind == 3:
        p = list(parts); p[2] = "login"; return ",".join(p)
    if kind == 4:
        p = list(parts); p[3] = "not-a-date"; return ",".join(p)
    if kind == 5:
        p = list(parts); p[4] = "N/A"; return ",".join(p)
    return ""


n = 0
bad = 0
written = 0
with open(OUT, "w") as f:
    f.write("event_id,user_id,type,produced_at,amount\n")
    written += 31
    while written < TARGET_BYTES:
        chunk = []
        clen = 0
        for _ in range(100000):
            n += 1
            t = pick_type()
            parts = ["evt-%010d" % n,
                     "%d" % random.randint(1, 100000),
                     t, ts(), amount_for(t)]
            if random.random() < 0.0005:
                line = corrupt(parts)
                bad += 1
            else:
                line = ",".join(parts)
            line += "\n"
            chunk.append(line)
            clen += len(line)
        f.write("".join(chunk))
        written += clen
        sys.stderr.write("  %d / %d bytes\n" % (written, TARGET_BYTES))
        sys.stderr.flush()

sys.stderr.write("DONE rows=%d corrupted=%d bytes=%d file=%s\n"
                 % (n, bad, written, OUT))
if written < 200 * 1024 * 1024:
    sys.exit(1)
