#!/usr/bin/env python3
"""Generate the four re-import shapes of fixtures/showcase.json.

Each generated document is a normal prismbench `load` manifest (one rack).
All shapes preserve the same four physical panes with the same scored
opportunities and scan aliases; they only change how the records are batched,
ordered, padded with empty slots and repeated.

Usage: python3 work/make_variants.py [fixtures/showcase.json] [output_dir]
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'fixtures' / 'showcase.json'
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / 'manifests'
OUT.mkdir(parents=True, exist_ok=True)

document = json.loads(FIXTURE.read_text(encoding='utf-8'))
rack = document['racks'][0]
rows = [copy.deepcopy(slot) for shard in rack['shards'] for slot in shard['slots'] if slot]
# rows: 0 scan-a      -> pane-a amber 3/4
#       1 scan-b      -> pane-b blue  3/4
#       2 scan-c      -> pane-c green 1/4
#       3 scan-d      -> pane-d rose  1/4
#       4 scan-a-return -> pane-a amber 3/4 (second scan alias)
assert [r['pane'] for r in rows] == ['pane-a', 'pane-b', 'pane-c', 'pane-d', 'pane-a']


def manifest(run, title, shards):
    return {'racks': [{
        'book': {'run': run, 'title': title, 'expected': 4},
        'shards': shards,
        'estimate': {'id': f'{run}-estimate', 'run': run},
    }]}


variants = {
    # 一片：全部报送记录合进同一个分片（含同一实物的两个扫描别名）。
    'show-one': manifest('show-one', 'showcase 一片合批', [
        {'run': 'show-one', 'shard': 'single-piece', 'slots': rows},
    ]),
    # 乱序片：分片到达顺序与片内顺序都打乱。
    'show-shuffle': manifest('show-shuffle', 'showcase 乱序分片', [
        {'run': 'show-shuffle', 'shard': 'arrives-first', 'slots': [rows[4], None, rows[3]]},
        {'run': 'show-shuffle', 'shard': 'middle', 'slots': [rows[2], rows[0]]},
        {'run': 'show-shuffle', 'shard': 'arrives-last', 'slots': [None, rows[1]]},
    ]),
    # 含空位：大量 null 空位，且最后一片不满。
    'show-gaps': manifest('show-gaps', 'showcase 空位与末片不满', [
        {'run': 'show-gaps', 'shard': 'gap-north', 'slots': [None, rows[1], None, rows[0]]},
        {'run': 'show-gaps', 'shard': 'gap-south', 'slots': [rows[3], None, rows[2], None]},
        {'run': 'show-gaps', 'shard': 'last-partial', 'slots': [rows[4], None]},
    ]),
    # 重复上报：整分片重复报送一次（同名同体，重放不改变报告），
    # 同一扫描号换分片再报，以及同一实物的别名再次上报。
    'show-dup': manifest('show-dup', 'showcase 重复上报', [
        {'run': 'show-dup', 'shard': 'full-report', 'slots': rows},
        {'run': 'show-dup', 'shard': 'full-report', 'slots': copy.deepcopy(rows)},
        {'run': 'show-dup', 'shard': 'same-scan-again', 'slots': [copy.deepcopy(rows[0])]},
        {'run': 'show-dup', 'shard': 'alias-again', 'slots': [copy.deepcopy(rows[4])]},
    ]),
}

for name, payload in variants.items():
    path = OUT / f'{name}.json'
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {path}')
