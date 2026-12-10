import random
import time
import tracemalloc
from fractions import Fraction

from .register import Rejected, entries, shape
from .yieldfit import calculate


def fixtures(document):
    shape(document, 'racks')
    return entries(document['racks'], 1, 16)


def receive(service, document):
    reports = {}
    for rack in fixtures(document):
        shape(rack, 'book', 'shards', 'estimate')
        service.execute('open', [rack['book']])
        for shard in entries(rack['shards'], 1, 128):
            service.execute('shard', [shard])
        report = service.execute('estimate', [rack['estimate']])
        reports[report['run']] = report
    return reports


def demo(service, document):
    normal = receive(service, document)['routine']
    run = normal['run']
    service.execute('base', [{'base': 'portable', 'label': '两窗便携', 'windows': 2, 'quantity': 1}])
    service.execute('booking', [{'order': 'weekday', 'run': run, 'classroom': '光学一桌', 'minimum_chance': {'n': 7, 'd': 10}}])
    planned = service.execute('schedule', [{'plan': 'first-plan', 'order': 'weekday', 'estimate': 'routine-estimate',
                                            'base': 'portable', 'spare': None}])
    service.execute('inspect-many', [[{'run': run, 'scan': scan, 'operator': 'lin', 'minute': minute, 'result': 'clear'}
                                      for scan, minute in [('scan-a', 10), ('scan-b', 12)]]])
    packed = service.execute('pack', [{'plan': 'first-plan', 'box': 'first-box', 'scans': ['scan-a', 'scan-b'],
                                       'minute': 15, 'packer': 'xu'}])
    receipt = service.execute('pickup', [{'box': 'first-box', 'teacher': 'lu', 'minute': 18, 'seal': packed['seal']}])
    return {'projection': normal, 'plan': planned, 'box': receipt, 'wheel': service.execute('series', ['first-box', 'lu', 1, 3]),
            'stock': service.execute('stock', ['portable'])}


def workload(count, chance):
    return [{'pane': f'pane-{index:03}', 'color': 'amber', 'opportunity': {'n': chance.numerator, 'd': chance.denominator}}
            for index in range(count)]


def benchmark(rounds, size):
    data = workload(size, Fraction(13, 23))
    ticks = []
    tracemalloc.start()
    try:
        start = time.perf_counter()
        for _ in range(rounds):
            begin = time.perf_counter_ns()
            estimate = calculate(data, size)
            ticks.append(time.perf_counter_ns() - begin)
            if not estimate['complete']:
                raise Rejected('benchmark', 'benchmark did not reach fixed rack size')
        elapsed = time.perf_counter() - start
        _, memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    ticks.sort()
    return {'items': size * rounds, 'racks': rounds, 'panes_per_rack': size, 'panes_per_second': round(size * rounds / elapsed, 2),
            'p95_ms': round(ticks[(95 * rounds + 99) // 100 - 1] / 1_000_000, 6), 'peak_bytes': memory}


def verify_nominal(seed, repeats):
    randomizer = random.Random(seed)
    for index in range(repeats):
        count = randomizer.randint(1, 24)
        chance = Fraction(randomizer.randint(0, 7), 7)
        data = workload(count, chance)
        expected = calculate(data, count)
        randomizer.shuffle(data)
        if expected != calculate(data, count):
            raise Rejected('invariant', f'roster permutation changed report {index}')
        masses = [Fraction(row['chance']['n'], row['chance']['d']) for row in expected['distribution']]
        if sum(masses) != 1 or sum(j * weight for j, weight in enumerate(masses)) != count * chance:
            raise Rejected('invariant', f'the certified probability mass failed closure at {index}')
    return {'seed': seed, 'replayed': repeats, 'empty_complete': calculate([], 3)['complete'],
            'zero_mass_at_positive_counts': calculate(workload(3, Fraction()), 3)['survivals'][1]['chance']}
