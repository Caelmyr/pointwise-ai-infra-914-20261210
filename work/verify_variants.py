#!/usr/bin/env python3
"""Cross-check the showcase re-import shapes in var/variants.sqlite.

Asserts that one-shard, shuffled, gapped/partial-last and duplicate-report
re-ingestion all yield the same physical count, the exact per-count
distribution, the 7/10 gate decision and the real quote recommendation as
the canonical showcase rack.
"""
import json
import sys
from pathlib import Path

from prismbench.workflow import BenchService

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'var' / 'variants.sqlite'
OUT = ROOT / 'work' / 'transcripts' / '13-variants-check.json'

RUNS = ['showcase', 'show-one', 'show-shuffle', 'show-gaps', 'show-dup']
KEYS = ('present', 'complete', 'mean_count', 'averaged_chance', 'nominal_chance',
        'is_uniform', 'variance', 'method', 'distribution', 'survivals')
FLOOR = {'n': 7, 'd': 10}

desk = BenchService(str(DB))

# Materials so the read-only quote entry can evaluate scheduling feasibility.
desk.execute('base', [{'base': 'portable', 'label': '两窗便携', 'windows': 2, 'quantity': 1}])
desk.execute('base', [{'base': 'studio', 'label': '三窗常设', 'windows': 3, 'quantity': 1}])
desk.execute('spare', [{'spare': 'demonstrator', 'color': 'rose',
                        'witness': 'certificate-a', 'glass': 'spare-rose'}])

records = {}
canonical_forecast = None
failures = []

for run in RUNS:
    estimate_id = f'{run}-estimate'
    report = desk.execute('projection', [estimate_id])
    forecast = {key: report[key] for key in KEYS}
    if run == 'showcase':
        canonical_forecast = forecast
    elif forecast != canonical_forecast:
        failures.append(f'{run}: forecast differs from canonical showcase')

    panes = desk.execute('panes', [run])
    alias_a = desk.execute('aliases', [run, 'pane-a'])
    layout = desk.execute('layout', [run])
    acceptance = desk.execute('acceptance', [estimate_id, 4, FLOOR])
    gate2 = next(row for row in acceptance['requirements'] if row['required'] == 2)

    order = f'{run}-order'
    desk.execute('booking', [{'order': order, 'run': run,
                              'classroom': '变体对照桌', 'minimum_chance': FLOOR}])
    quote = desk.execute('quote', [{
        'plan': f'quote-{run}', 'order': order, 'estimate': estimate_id,
        'base': 'portable', 'spare': None}])['quoted']

    records[run] = {
        'physical_panes': len(panes),
        'pane_ids': [p['pane'] for p in panes],
        'pane_a_scans': alias_a['scans'],
        'layout': {'shards': layout['count'], 'capacity': layout['capacity'], 'padding': layout['padding']},
        'mean_count': report['mean_count'],
        'pmf': [(cell['count'], cell['chance']) for cell in report['distribution']],
        'tail_at_least_2': report['survivals'][2]['chance'],
        'gate_need_2': gate2,
        'quote': quote,
    }

    if len(panes) != 4:
        failures.append(f'{run}: expected 4 physical panes, got {len(panes)}')
    if alias_a['scans'] != ['scan-a', 'scan-a-return']:
        failures.append(f'{run}: pane-a aliases wrong: {alias_a["scans"]}')
    if gate2['chance'] != {'n': 187, 'd': 256} or not gate2['above_floor']:
        failures.append(f'{run}: gate need-2 not 187/256 above floor: {gate2}')
    if quote['modeled_tail'] != {'n': 187, 'd': 256} or quote['recommendation'] != 'queue':
        failures.append(f'{run}: quote decision wrong: {quote}')

result = {'db': str(DB), 'floor': FLOOR, 'records': records, 'failures': failures}
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')

for run, rec in records.items():
    tail = rec['tail_at_least_2']
    gate = rec['gate_need_2']
    print(f"{run:14s} panes={rec['physical_panes']} shards={rec['layout']['shards']} "
          f"padding={rec['layout']['padding']} P(>=2)={tail['n']}/{tail['d']} "
          f"gate7/10={gate['above_floor']} quote={rec['quote']['recommendation']}")

if failures:
    print('\nFAILURES:')
    for item in failures:
        print(' -', item)
    sys.exit(1)
print(f'\nAll {len(RUNS)} ingest shapes recompute the same showcase distribution and decision.')
print('transcript:', OUT)
