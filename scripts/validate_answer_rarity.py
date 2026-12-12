#!/usr/bin/env python3
"""Read-only completion check for explicitly selected populated question JSONs.

Usage: python scripts/validate_answer_rarity.py path/to/question.json [...]
This command never assigns tiers, rewrites files, scans the bank, or promotes data.
"""
import argparse
import json
from pathlib import Path

TIERS = ('plankton', 'tooclever', 'schooler', 'rare', 'deepcut', 'krillion')


def inspect_question(path):
    result = {'file': str(path), 'answers': 0, 'missingTier': 0,
              'invalidTier': 0, 'tierCounts': dict.fromkeys(TIERS, 0), 'errors': []}
    try:
        question = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        result['errors'].append(str(error))
        return result
    answers = question.get('answers') if isinstance(question, dict) else None
    if not isinstance(answers, list) or not answers:
        result['errors'].append('A completed question requires a nonempty answers array; drafts and idea lists are not completion candidates.')
        return result
    result['answers'] = len(answers)
    for index, answer in enumerate(answers):
        if not isinstance(answer, dict):
            result['missingTier'] += 1
            result['errors'].append(f'answers[{index}]: answer must be an object with its own tier field')
            continue
        tier = answer.get('tier')
        if tier is None or tier == '':
            result['missingTier'] += 1
            result['errors'].append(f'answers[{index}]: missing or empty tier')
        elif not isinstance(tier, str) or tier not in TIERS:
            result['invalidTier'] += 1
            result['errors'].append(f'answers[{index}]: invalid tier {tier!r}')
        else:
            result['tierCounts'][tier] += 1
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('questions', nargs='+', type=Path, help='Explicit completed question JSON paths (no automatic scan)')
    args = parser.parse_args(argv)
    failed = False
    for path in args.questions:
        result = inspect_question(path)
        result['ok'] = not result['errors']
        failed |= not result['ok']
        result['errorCount'] = len(result['errors'])
        result['errors'] = result['errors'][:20]
        print(json.dumps(result, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
