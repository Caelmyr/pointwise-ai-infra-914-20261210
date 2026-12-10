import hashlib

from ..register import Rejected, bounded, encoded, entries, identifier, shape


def submission(value):
    shape(value, 'plan', 'box', 'scans', 'minute', 'packer')
    return {'plan': identifier(value['plan']), 'box': identifier(value['box']),
            'scans': [identifier(item) for item in entries(value['scans'], 1, 3)],
            'minute': bounded(value['minute'], 0, 1000000), 'packer': identifier(value['packer'])}


def arrange(passed, spare):
    rows = [{'slot': slot, 'kind': 'run', 'pane': row['pane'], 'color': row['color'], 'source': row['scan']}
            for slot, row in enumerate(passed, 1)]
    if spare:
        rows.append({'slot': len(rows) + 1, 'kind': 'certified-spare', 'pane': spare['glass'],
                     'color': spare['color'], 'source': spare['witness']})
    return rows


def seal(request, plan, windows):
    package = {'request': request, 'run': plan['run'], 'base': plan['spec']['base'], 'spare': plan['spec']['spare'],
               'order': plan['spec']['order'], 'windows': windows}
    package['seal'] = hashlib.sha256(encoded(package).encode()).hexdigest()
    return package


def validate_seal(package):
    clean = {key: value for key, value in package.items() if key != 'seal'}
    if hashlib.sha256(encoded(clean).encode()).hexdigest() != package['seal']:
        raise Rejected('seal', 'box receipt no longer matches its sealed window map')
    return package


def print_insert(package):
    labels = [f"{item['slot']}: {item['color']} ({item['pane']})" for item in package['windows']]
    return '\n'.join([package['request']['box'], *labels]) + '\n'


def paper_map(package, previous):
    groups = {}
    for item in package['windows']:
        source = item['kind']
        groups.setdefault(source, []).append({'slot': item['slot'], 'pane': item['pane'], 'witness': item['source']})
    return {'box': package['request']['box'], 'seal': package['seal'], 'sources': groups,
            'reserved': previous}


def match_windows(package, selected):
    slots = [bounded(slot, 1, len(package['windows'])) for slot in entries(selected, 1, 3)]
    if len(set(slots)) != len(slots):
        raise Rejected('duplicate', 'each requested window can only be sampled once')
    return [package['windows'][slot - 1] for slot in slots]


def crate_counts(boxes):
    counted = {}
    for row in boxes:
        base = row['base']
        bins = counted.setdefault(base, {'boxes': 0, 'windows': 0, 'spares': 0})
        bins['boxes'] += 1
        bins['windows'] += len(row['windows'])
        bins['spares'] += int(row['spare'] is not None)
    return [{'base': base, **counts} for base, counts in sorted(counted.items())]


def rotation_card(package):
    windows = package['windows']
    turns = [{'current': row['slot'], 'next': windows[(row['slot']) % len(windows)]['slot'], 'pane': row['pane']}
             for row in windows]
    return {'box': package['request']['box'], 'windows': len(windows), 'turns': turns}
