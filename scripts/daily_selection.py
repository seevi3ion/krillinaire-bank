"""Deterministic, randomized daily selection from the ready Dev pool."""
from collections import Counter
from random import Random

DAILY_BATCH_SIZE = 10
MAX_PER_PACK = 3


def select_daily(candidates, date_key, size=DAILY_BATCH_SIZE, max_per_pack=MAX_PER_PACK):
    """candidates: iterable of (question_id, broad pack); return ordered IDs or [].

    Randomize each pack's questions and category tie breaks. Spread selections
    over as many packs as possible; never exceed the cap. The same date and
    unchanged pool give the same result regardless of filesystem order.
    """
    if size < 1 or max_per_pack < 1:
        raise ValueError("size and max_per_pack must be positive")
    rng = Random("krillinaire-daily:" + date_key)
    buckets = {}
    seen = set()
    for qid, pack in sorted(candidates):
        if qid in seen:
            raise ValueError(f"Duplicate Dev ID: {qid}")
        seen.add(qid)
        buckets.setdefault(pack, []).append(qid)
    if sum(min(len(items), max_per_pack) for items in buckets.values()) < size:
        return []
    for pack in sorted(buckets):
        rng.shuffle(buckets[pack])
    counts = Counter()
    selected = []
    previous = None
    for _ in range(size):
        eligible = sorted(p for p, items in buckets.items() if items and counts[p] < max_per_pack)
        minimum = min(counts[p] for p in eligible)
        choices = [p for p in eligible if counts[p] == minimum]
        alternatives = [p for p in choices if p != previous]
        pack = rng.choice(alternatives or choices)
        selected.append(buckets[pack].pop())
        counts[pack] += 1
        previous = pack
    return selected
