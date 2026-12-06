import unittest
from collections import Counter

from daily_selection import select_daily


class DailySelectionTests(unittest.TestCase):
    def setUp(self):
        self.pool = [(f"{p}-{i:03}", p) for p in ("geography", "science", "cinema", "sports", "words") for i in range(20)]

    def test_balanced_unique_ten(self):
        picks = select_daily(self.pool, "2026-12-07")
        self.assertEqual(len(picks), 10)
        self.assertEqual(len(set(picks)), 10)
        counts = Counter(dict(self.pool)[q] for q in picks)
        self.assertEqual(set(counts.values()), {2})
        self.assertEqual(len(counts), 5)

    def test_single_category_and_underfilled_skip(self):
        self.assertEqual(select_daily([(str(i), "geography") for i in range(50)], "2026-12-07"), [])
        self.assertEqual(select_daily(self.pool[:9], "2026-12-07"), [])

    def test_four_packs_are_enough(self):
        pool = [(f"{p}-{i}", p) for p in ("geography", "science", "sports", "words") for i in range(3)]
        picks = select_daily(pool, "2026-12-07")
        self.assertEqual(len(picks), 10)
        counts = Counter(dict(pool)[q] for q in picks)
        self.assertLessEqual(max(counts.values()), 3)
        self.assertEqual(len(counts), 4)

    def test_stable_retry_and_random_dates(self):
        same = select_daily(self.pool, "2026-12-07")
        self.assertEqual(same, select_daily(reversed(self.pool), "2026-12-07"))
        self.assertNotEqual(same, select_daily(self.pool, "2026-12-08"))
        self.assertNotEqual(set(same), set(q for q, _ in sorted(self.pool)[:10]))

    def test_unbalanced_pool_with_insufficient_capacity(self):
        pool = [(str(i), "geography") for i in range(20)] + [("science-1", "science"), ("sports-1", "sports"), ("words-1", "words")]
        self.assertEqual(select_daily(pool, "2026-12-07"), [])

    def test_duplicates_rejected(self):
        with self.assertRaises(ValueError):
            select_daily(self.pool + [self.pool[0]], "2026-12-07")


if __name__ == "__main__":
    unittest.main()
