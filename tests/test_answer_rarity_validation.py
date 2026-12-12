import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('rarity', Path(__file__).resolve().parents[1] / 'scripts/validate_answer_rarity.py')
rarity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rarity)


class RarityCompletionTests(unittest.TestCase):
    def check(self, value):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'question.json'
            path.write_text(json.dumps(value), encoding='utf-8')
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = rarity.main([str(path)])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
            return code, json.loads(output.getvalue())

    def test_all_six_exact_tiers_pass_and_are_counted(self):
        code, result = self.check({'answers': [{'text': t, 'tier': t, 'custom': 'preserve'} for t in rarity.TIERS]})
        self.assertEqual(code, 0)
        self.assertEqual(result['missingTier'], 0)
        self.assertEqual(result['invalidTier'], 0)
        self.assertTrue(all(count == 1 for count in result['tierCounts'].values()))

    def test_bare_strings_and_missing_fields_fail(self):
        code, result = self.check({'tier': 'rare', 'answers': ['A', {'text': 'B'}, {'text': 'C', 'rarity': 'rare'}]})
        self.assertEqual(code, 1)
        self.assertEqual(result['missingTier'], 3)

    def test_empty_and_null_fail(self):
        code, result = self.check({'answers': [{'text': 'A', 'tier': ''}, {'text': 'B', 'tier': None}]})
        self.assertEqual(code, 1)
        self.assertEqual(result['missingTier'], 2)

    def test_display_names_unknown_values_and_wrong_types_fail(self):
        bad = ['Common', 'Rare', 'unassigned', 'unrated', 'common', 'Rare ', [], {}, True, 1]
        code, result = self.check({'answers': [{'text': str(i), 'tier': tier} for i, tier in enumerate(bad)]})
        self.assertEqual(code, 1)
        self.assertEqual(result['invalidTier'], len(bad))

    def test_zero_answer_drafts_and_idea_lists_are_not_completed(self):
        for value in [{'answers': []}, {'prompt': 'Draft'}, [{'prompt': 'Idea', 'approved': False}]]:
            with self.subTest(value=value):
                code, result = self.check(value)
                self.assertEqual(code, 1)
                self.assertFalse(result['ok'])

    def test_checks_all_answers_not_a_sample(self):
        answers = [{'text': str(i), 'tier': 'rare'} for i in range(1001)]
        answers[-1].pop('tier')
        code, result = self.check({'answers': answers})
        self.assertEqual(code, 1)
        self.assertEqual(result['answers'], 1001)
        self.assertEqual(result['missingTier'], 1)
        self.assertIn('1000', result['errors'][0])


if __name__ == '__main__':
    unittest.main()
