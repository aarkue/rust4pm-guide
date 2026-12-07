"""The same eventually-follows count as src/bin/eventually_follows.rs, in plain Python."""
import sys
import time

import r4pm
from r4pm import bindings as b

proj = r4pm.import_item("EventLogActivityProjection", sys.argv[1])
variants = b.get_variants(proj)
start = time.perf_counter()
counts = {}
for v in variants:
    acts, freq = v["activities"], v["count"]
    seen = set()
    for i, first in enumerate(acts):
        for second in acts[i + 1:]:
            if (first, second) not in seen:
                seen.add((first, second))
                counts[(first, second)] = counts.get((first, second), 0) + freq
print(f"python: {1000 * (time.perf_counter() - start):8.2f} ms")
print("A_Validating after A_Incomplete in", counts.get(("A_Incomplete", "A_Validating")), "cases")
