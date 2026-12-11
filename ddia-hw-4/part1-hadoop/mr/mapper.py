#!/usr/bin/env python
# mapper: валидные строки -> "type\t1\tamount", битые идут в счетчик (reporter:counter в stderr)
import re
import sys

VALID_TYPES = ("view", "click", "add_to_cart", "purchase", "refund")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")

good = 0
bad = 0

for line in sys.stdin:
    line = line.rstrip("\r\n")
    if not line:
        bad += 1
        continue

    parts = line.split(",")
    ok = (len(parts) == 5)
    if ok:
        event_id, user_id, etype, produced_at, amount = parts
        if not event_id or etype not in VALID_TYPES or not amount:
            ok = False
    if ok:
        try:
            ok = int(user_id) > 0
        except ValueError:
            ok = False
    if ok:
        try:
            ok = float(amount) >= 0.0
        except ValueError:
            ok = False
    if ok:
        ok = TS_RE.match(produced_at) is not None

    if not ok:
        bad += 1
        continue

    good += 1
    sys.stdout.write("%s\t1\t%s\n" % (etype, amount))

sys.stdout.flush()
sys.stderr.write("reporter:counter:HW4-DataQuality,Bad input lines,%d\n" % bad)
sys.stderr.write("reporter:counter:HW4-DataQuality,Good input lines,%d\n" % good)
