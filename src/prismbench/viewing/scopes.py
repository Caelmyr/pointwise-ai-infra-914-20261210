import re

from ..register import Rejected, bounded, identifier, shape


def delivery(raw):
    shape(raw, 'box', 'teacher', 'minute', 'seal')
    token = raw['seal']
    if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f]{64}', token):
        raise Rejected('seal', 'present the printed seal on the physical box')
    return {'box': identifier(raw['box']), 'teacher': identifier(raw['teacher']),
            'minute': bounded(raw['minute'], 0, 1000000), 'seal': token}


def view_window(label, slot):
    permitted = bounded(slot, 1, len(label['windows']))
    next_window = 1 if permitted == len(label['windows']) else permitted + 1
    return {'box': label['box'], 'slot': permitted, 'window': label['windows'][permitted - 1], 'rotate_to': next_window}


def manifest(box, pickup):
    grid = [dict(window) for window in box['windows']]
    return {'box': pickup['box'], 'order': box['order'], 'holder': pickup['teacher'], 'received_at': pickup['minute'],
            'seal': pickup['seal'], 'base': box['base'], 'windows': grid}


def shutters(receipt, turns, first):
    count = len(receipt['windows'])
    start = bounded(first, 1, count)
    turns = bounded(turns, 1, 32)
    return [view_window(receipt, (start + index - 1) % count + 1) for index in range(turns)]


def materials(label):
    counts = {}
    for item in label['windows']:
        shades = counts.setdefault(item['kind'], {})
        shades[item['color']] = shades.get(item['color'], 0) + 1
    return {'box': label['box'], 'colors_by_source': counts, 'window_count': len(label['windows'])}


def hand_receipts(assignments):
    attendance = []
    for row in assignments:
        info = materials(row)
        attendance.append({'box': row['box'], 'order': row['order'], 'at': row['received_at'],
                           'windows': info['window_count'], 'base': row['base']})
    return attendance


def lamp_chart(receipt, wanted):
    selected = [row['slot'] for row in receipt['windows'] if row['color'] == wanted]
    return {'box': receipt['box'], 'teacher': receipt['holder'], 'color': wanted, 'windows': selected}


def optical_path(label, slot):
    scope = view_window(label, slot)
    window = scope['window']
    line = f"[{scope['slot']}] {window['color']} -> [{scope['rotate_to']}]"
    return {'when_opened': line, 'source': window['source'], 'physical': window['pane']}


def signout_list(tickets, boundary):
    checks = []
    for ticket in tickets:
        if ticket['received_at'] <= boundary:
            checks.append({'teacher': ticket['holder'], 'box': ticket['box'], 'order': ticket['order'],
                           'minute': ticket['received_at'], 'windows': len(ticket['windows'])})
    return sorted(checks, key=lambda row: (row['minute'], row['box']))


def window_positions(receipt, sources):
    groups = {source: [] for source in sources}
    for window in receipt['windows']:
        if window['kind'] in groups:
            groups[window['kind']].append({'slot': window['slot'], 'pane': window['pane'], 'color': window['color']})
    return groups
