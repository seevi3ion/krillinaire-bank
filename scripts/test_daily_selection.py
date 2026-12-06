import unittest
from collections import Counter

from daily_selection import select_daily
from dev_coverage import coverage_error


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


class DevCoverageTests(unittest.TestCase):
    @staticmethod
    def bank(n, kind="broad", **kwargs):
        return {"coverageClass": kind, "answers": [{"text": f"item {i}"} for i in range(n)], **kwargs}

    def test_broad_samples_rejected(self):
        self.assertIsNotNone(coverage_error(self.bank(50)))
        self.assertIsNotNone(coverage_error(self.bank(4999)))
        self.assertIsNone(coverage_error(self.bank(5000)))

    def test_very_broad_threshold(self):
        self.assertIsNotNone(coverage_error(self.bank(9999, "very-broad")))
        self.assertIsNone(coverage_error(self.bank(10000, "very-broad")))

    def test_limited_evidence_required_and_fixed_list_complete(self):
        self.assertIsNotNone(coverage_error(self.bank(118, "limited")))
        evidence = {"expectedCount": 118, "source": "https://example.org/list", "reason": "official fixed list", "fixedList": True}
        self.assertIsNone(coverage_error(self.bank(118, "limited", coverageEvidence=evidence)))
        self.assertIsNotNone(coverage_error(self.bank(117, "limited", coverageEvidence=evidence)))
        self.assertIsNotNone(coverage_error(self.bank(119, "limited", coverageEvidence=evidence)))

    def test_limited_estimate_requires_eighty_percent(self):
        evidence = {"expectedCount": 500, "source": "https://example.org/list", "reason": "documented whole-domain estimate", "fixedList": False}
        self.assertIsNotNone(coverage_error(self.bank(399, "limited", coverageEvidence=evidence)))
        self.assertIsNone(coverage_error(self.bank(400, "limited", coverageEvidence=evidence)))

    def test_aliases_and_normalized_duplicates_do_not_inflate(self):
        q = self.bank(4999)
        q["answers"].append({"text": "THE item 0", "aliases": ["additional alias"]})
        self.assertIsNotNone(coverage_error(q))


if __name__ == "__main__":
    unittest.main()
