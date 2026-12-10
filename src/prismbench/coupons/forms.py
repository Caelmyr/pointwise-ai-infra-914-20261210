from ..register import Rejected, bounded, entries, identifier, ratio, probability, shape, text

COLORS = ('amber', 'blue', 'green', 'rose')


def color(value):
    if value not in COLORS:
        raise Rejected('color', 'use a workshop palette color')
    return value


def intake(value):
    shape(value, 'run', 'shard', 'slots')
    results = []
    slots = entries(value['slots'], 1, 256)
    for raw in slots:
        if raw is None:
            continue
        shape(raw, 'scan', 'pane', 'color', 'opportunity')
        results.append({'scan': identifier(raw['scan']), 'pane': identifier(raw['pane']),
                        'color': color(raw['color']), 'opportunity': ratio(probability(raw['opportunity']))})
    if len({row['scan'] for row in results}) != len(results):
        raise Rejected('duplicate', 'a shard must list each scan once')
    return {'run': identifier(value['run']), 'shard': identifier(value['shard']), 'slots': len(slots),
            'rows': sorted(results, key=lambda row: row['scan'])}


def run_card(value):
    shape(value, 'run', 'title', 'expected')
    return {'run': identifier(value['run']), 'title': text(value['title']),
            'expected': bounded(value['expected'], 1, 128)}


def shard_breakdown(shards):
    total = 0
    blank = 0
    for page in shards:
        total += page['slots']
        blank += page['slots'] - page['used']
    return {'count': len(shards), 'capacity': total, 'padding': blank, 'shards': shards}


def inventory_rows(items):
    by_tone = {name: {'panes': 0, 'scan_aliases': 0} for name in COLORS}
    for item in items:
        counter = by_tone[item['color']]
        counter['panes'] += 1
        counter['scan_aliases'] += len(item['scans'])
    return [{'color': name, **counts} for name, counts in by_tone.items()]


def roster_window(panes, after, count):
    if after is not None:
        identifier(after)
    count = bounded(count, 1, 128)
    requested = [item for item in panes if after is None or item['pane'] > after]
    next_id = requested[count - 1]['pane'] if len(requested) > count else None
    return {'items': requested[:count], 'next': next_id, 'left': max(0, len(requested) - count)}


def compare_racks(first, second):
    left = {item['pane']: item for item in first}
    right = {item['pane']: item for item in second}
    common = []
    for pane in sorted(left.keys() & right.keys()):
        a, b = left[pane], right[pane]
        common.append({'pane': pane, 'same_color': a['color'] == b['color'],
                       'same_opportunity': a['opportunity'] == b['opportunity']})
    return {'left_only': sorted(left.keys() - right.keys()), 'right_only': sorted(right.keys() - left.keys()), 'common': common}
