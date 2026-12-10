from ..coupons import color
from ..register import Rejected, bounded, identifier, shape, text


def base(value):
    shape(value, 'base', 'label', 'windows', 'quantity')
    return {'base': identifier(value['base']), 'label': text(value['label']),
            'windows': bounded(value['windows'], 2, 3), 'quantity': bounded(value['quantity'], 1, 5000)}


def certified(value):
    shape(value, 'spare', 'color', 'witness', 'glass')
    return {'spare': identifier(value['spare']), 'color': color(value['color']),
            'witness': identifier(value['witness']), 'glass': identifier(value['glass'])}


def fit(kit, adjoined, recorded):
    total = len(adjoined) + int(recorded is not None)
    if kit['windows'] != total:
        raise Rejected('fit', 'bring one pane for every open base window')
    if recorded and recorded['glass'] in adjoined:
        raise Rejected('fit', 'certified spare is also listed among the selected panes')
    return total


def stock_view(row, holds, used):
    free = row['quantity'] - holds - used
    return {**dict(row), 'allocated': holds, 'used': used, 'free': free}


def spare_view(row, status):
    return {**dict(row), 'status': status}


def movement(value):
    shape(value, 'ticket', 'base', 'delta', 'clerk')
    amount = bounded(value['delta'], -5000, 5000)
    if amount == 0:
        raise Rejected('stock', 'stock movement needs a nonzero amount')
    return {'ticket': identifier(value['ticket']), 'base': identifier(value['base']),
            'delta': amount, 'clerk': identifier(value['clerk'])}


def related_parts(base_count, available, include_held):
    needed = bounded(base_count, 2, 3)
    return sorted([row for row in available if row['windows'] == needed and (row['free'] or include_held)],
                  key=lambda row: (-row['free'], row['base']))
