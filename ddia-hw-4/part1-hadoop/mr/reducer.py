#!/usr/bin/env python
# reducer, он же combiner: суммирует count и amount по типам.
# формат входа совпадает с выходом, поэтому можно использовать как combiner
import sys

counts = {}
sums = {}

for line in sys.stdin:
    parts = line.rstrip("\r\n").split("\t")
    if len(parts) != 3:
        continue
    etype, cnt, amt = parts
    try:
        c = int(cnt)
        a = float(amt)
    except ValueError:
        continue
    counts[etype] = counts.get(etype, 0) + c
    sums[etype] = sums.get(etype, 0.0) + a

for etype in sorted(counts):
    sys.stdout.write("%s\t%d\t%.2f\n" % (etype, counts[etype], sums[etype]))
sys.stdout.flush()
