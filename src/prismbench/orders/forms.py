from fractions import Fraction

from ..register import Rejected, bounded, identifier, probability, ratio, shape, text


def booking(value):
    shape(value, 'order', 'run', 'classroom', 'minimum_chance')
    return {'order': identifier(value['order']), 'run': identifier(value['run']), 'classroom': text(value['classroom']),
            'minimum_chance': ratio(probability(value['minimum_chance']))}


def request(raw):
    shape(raw, 'plan', 'order', 'estimate', 'base', 'spare')
    return {**{key: identifier(raw[key]) for key in ('plan', 'order', 'estimate', 'base')},
            'spare': None if raw['spare'] is None else identifier(raw['spare'])}


def evaluate(order, report, base, spare):
    needed = base['windows'] - int(spare is not None)
    q = report['survivals'][needed]['chance'] if needed < len(report['survivals']) else {'n': 0, 'd': 1}
    available = base['free'] > 0 and (not spare or spare['status'] == 'available')
    floor = order['minimum_chance']
    clears = Fraction(q['n'], q['d']) >= Fraction(floor['n'], floor['d'])
    return {'windows': base['windows'], 'needed_from_rack': needed, 'modeled_tail': q, 'clears_floor': clears,
            'materials_available': available, 'recommendation': 'queue' if clears and available else 'hold'}


def manual_note(value):
    shape(value, 'worker', 'reason')
    return {'worker': identifier(value['worker']), 'reason': text(value['reason'])}


def read_order_card(row):
    return {'order': row['id'], 'run': row['run'], 'classroom': row['classroom'],
            'minimum_chance': {'n': row['n'], 'd': row['d']}}


def work_stop(plan, maximum):
    maximum = bounded(maximum, 1, 128)
    return {'plan': plan['spec']['plan'], 'required': min(plan['quoted']['needed_from_rack'], maximum),
            'rejected_after': maximum}


def hold_status(plan, stock):
    if not stock:
        return {'plan': plan['spec']['plan'], 'state': 'cancelled'}
    return {'plan': plan['spec']['plan'], 'state': stock['state'], 'base': stock['base'], 'spare': stock['spare']}


def calendar_entry(order, planned):
    if planned is None:
        return {'classroom': order['classroom'], 'order': order['order'], 'plan': None, 'state': 'awaiting'}
    return {'classroom': order['classroom'], 'order': order['order'], **planned}
