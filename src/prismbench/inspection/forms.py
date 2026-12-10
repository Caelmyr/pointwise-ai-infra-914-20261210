from ..register import Rejected, bounded, entries, identifier, shape


def signed(value):
    shape(value, 'run', 'scan', 'operator', 'minute', 'result')
    if value['result'] not in ('clear', 'returned'):
        raise Rejected('result', 'report whether the pane is clear or returned')
    return {'run': identifier(value['run']), 'scan': identifier(value['scan']),
            'operator': identifier(value['operator']), 'minute': bounded(value['minute'], 0, 1000000),
            'result': value['result']}


def envelope(value):
    received = [signed(item) for item in entries(value, 1, 256)]
    keys = [(row['run'], row['scan']) for row in received]
    if len(set(keys)) != len(keys):
        raise Rejected('duplicate', 'inspection envelope repeats a scan')
    return sorted(received, key=lambda item: (item['run'], item['scan']))


def checkpoint(records):
    groups = {'clear': 0, 'returned': 0}
    for item in records:
        groups[item['result']] += 1
    return {'received': len(records), 'outcomes': groups, 'last_minute': max((r['minute'] for r in records), default=None)}


def color_labels(roster, results):
    active = {item['pane']: item['color'] for item in roster}
    result = []
    for row in results:
        result.append({**row, 'color': active[row['pane']]})
    return result


def cover_by_pane(items):
    states = {}
    for row in items:
        outcomes = states.setdefault(row['pane'], set())
        outcomes.add(row['result'])
    return {key: sorted(results) for key, results in sorted(states.items())}


def inspect_match(history, pane, cutoff):
    relevant = [row for row in history if row['minute'] <= cutoff and row['pane'] == pane]
    if not relevant:
        return {'pane': pane, 'as_of': cutoff, 'status': 'waiting', 'scans': []}
    states = {row['result'] for row in relevant}
    phase = 'conflicted' if len(states) > 1 else next(iter(states))
    return {'pane': pane, 'as_of': cutoff, 'status': phase, 'scans': [row['scan'] for row in relevant]}


def stations(items):
    grouped = {}
    for row in items:
        grouped.setdefault(row['operator'], []).append(row)
    return [{'operator': clerk, **checkpoint(history)} for clerk, history in sorted(grouped.items())]


def uniform_receipt(item, state):
    def csv_value(value):
        return str(value).replace('"', '""')

    columns = ('run', 'scan', 'pane', 'operator', 'minute', 'result')
    return {**item, 'at_this_minute': state,
            'csv': ','.join('"' + csv_value(item[k]) + '"' for k in columns) + '\n'}


def rejects(items):
    by_pane = {}
    for row in items:
        if row['result'] == 'returned':
            by_pane.setdefault(row['pane'], []).append({'scan': row['scan'], 'minute': row['minute'], 'operator': row['operator']})
    return [{'pane': pane, 'witnesses': witnesses} for pane, witnesses in sorted(by_pane.items())]
