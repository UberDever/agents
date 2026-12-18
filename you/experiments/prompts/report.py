"""Regrade the answers offline from the CLI logs and optional sandbox results."""
import argparse
import hashlib
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

import compare


def key(row):
    return row['case'], row['profile'], row['trial']


def read(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if not rows or len(set(map(key, rows))) != len(rows):
        raise ValueError(f'Empty or duplicate observations in {path}')
    return rows


def verify(rows, checks):
    groups = compare.suites()
    index = {case['id']: (group, case) for group, cases in groups.items() for case in cases}
    if len({r['digest'] for r in rows}) != 1:
        raise ValueError('Different model digests')
    seen = defaultdict(set)
    scores = defaultdict(list)
    for row in rows:
        group, case = index[row['case']]
        flags = case.get('args', [])
        if row['prompt'] != case['prompt'] or row['args'] not in (flags, ['--think', *flags]):
            raise ValueError(f'Changed prompt or selection for {key(row)}')
        if case.get('correction') != row.get('correction') or ('correction' in case and not row['steered']):
            raise ValueError(f'Changed or missed correction for {key(row)}')
        if ('--think' in row['args']) != ('--think' in rows[0]['args']):
            raise ValueError('Mixed thinking modes')
        seen[row['profile']].add((row['case'], row['trial']))
        if 'grade' in case:
            passed = (row['status'] == 0 and compare.run.evidence(case, row['calls'])
                      and case['grade'](row['answer'], [c['name'] for c in row['calls']])[0])
            scores[group, row['profile']].append((row, passed))
        elif checks is not None and ('samples' in case or case.get('verifier')):
            check = checks.pop(key(row))
            if check['answer_sha256'] != hashlib.sha256(row['answer'].encode()).hexdigest():
                raise ValueError(f'Wrong script for {key(row)}')
            if 'samples' in case:
                scores[group, row['profile']].append((row, row['status'] == 0 and check['samples']['passed']))
                continue
            for layout in ('beside', 'home', 'rotated', 'argument'):
                # A path argument earns credit here only if the no-argument test failed.
                result = row['status'] == 0 and check.get(layout, {}).get('passed', False)
                scores[row['case'] + '/' + layout, row['profile']].append((row, result))
    if checks:
        raise ValueError('Unmatched execution results')
    if not all(s == next(iter(seen.values())) for s in seen.values()):
        raise ValueError('Unpaired observations')
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--checks', type=Path)
    parser.add_argument('--answers', action='store_true')
    args = parser.parse_args()
    rows = read(args.log)
    checks = {key(r): r for r in read(args.checks)} if args.checks else None
    scores = verify(rows, checks)
    for name in dict.fromkeys(r['profile'] for r in rows):
        subset = [r for r in rows if r['profile'] == name]
        times = [r['seconds'] for r in subset]
        print(f'{name:9} n={len(subset)} median={median(times):.2f}s total={sum(times):.2f}s '
              f'limits={sum(r["limit"] for r in subset)} retries={sum(r["retries"] for r in subset)}')
        for (group, profile), results in scores.items():
            if name != profile:
                continue
            misses = [r['case'] for r, passed in results if not passed]
            print(f'  {group:24} {len(results)-len(misses)}/{len(results)}',
                  '' if '/' in group else ' '.join(misses))
        if args.answers:
            for r in subset:
                print(r['case'], r['trial'], r['seconds'], r['answer'])


if __name__ == '__main__':
    main()
