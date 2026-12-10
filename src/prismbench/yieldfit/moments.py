from fractions import Fraction
from math import comb

from ..register import Rejected, bounded, ratio


def total_expected(panes):
    values = [Fraction(item['opportunity']['n'], item['opportunity']['d']) for item in panes]
    if not values:
        return Fraction(), Fraction(), False
    expected = sum(values, Fraction())
    return expected, expected / len(values), all(value == values[0] for value in values)


def item_distribution(opportunities):
    """Exact success-count law for one independent trial per physical pane.

    Every physical original contributes a Bernoulli trial with its own scored
    opportunity; scan aliases, shard boundaries, empty slots and arrival
    order have already been collapsed by the coupon roster.  The recurrence
    convolves the current count law with the next pane's one-pane law, so
    merging batches, shuffling shards or stopping at a partially filled last
    shard all recompute the same item-by-item distribution.  All cells stay
    exact ``Fraction`` values (the denominator is never averaged away).
    """
    pmf = [Fraction(1)]
    for chance in opportunities:
        if not 0 <= chance <= 1:
            raise Rejected('estimate', 'nominal opportunity is outside the unit interval')
        miss = 1 - chance
        grown = [Fraction(0)] * (len(pmf) + 1)
        for count, mass in enumerate(pmf):
            grown[count] += mass * miss
            grown[count + 1] += mass * chance
        pmf = grown
    return pmf


def homogeneous(n, p):
    if not 0 <= p <= 1:
        raise Rejected('estimate', 'nominal opportunity is outside the unit interval')
    scale = p.denominator ** n
    yes = p.numerator
    no = p.denominator - yes
    return [Fraction(comb(n, count) * yes ** count * no ** (n - count), scale) for count in range(n + 1)]


def tails(distribution):
    remaining = Fraction()
    cutoffs = []
    for index in range(len(distribution) - 1, -1, -1):
        remaining += distribution[index]
        cutoffs.append({'at_least': index, 'chance': ratio(remaining)})
    return list(reversed(cutoffs))


def interval(report, minimum, maximum):
    points = report['distribution']
    minimum = bounded(minimum, 0, len(points) - 1)
    maximum = bounded(maximum, minimum, len(points) - 1)
    chance = sum((Fraction(row['chance']['n'], row['chance']['d']) for row in points[minimum:maximum + 1]), Fraction())
    return {'minimum': minimum, 'maximum': maximum, 'chance': ratio(chance)}


def plan_lines(report, max_wanted, floor):
    max_wanted = bounded(max_wanted, 1, 128)
    pmf = report['survivals']
    rows = []
    for requested in range(1, max_wanted + 1):
        chance = Fraction(pmf[requested]['chance']['n'], pmf[requested]['chance']['d']) if requested < len(pmf) else Fraction()
        rows.append({'required': requested, 'chance': ratio(chance), 'above_floor': report['complete'] and chance >= floor})
    return rows


def spread(pmf):
    mean = sum((index * weight for index, weight in enumerate(pmf)), Fraction())
    return sum(((index - mean) ** 2 * weight for index, weight in enumerate(pmf)), Fraction())


def percentile(report, target):
    if not report['complete']:
        raise Rejected('projection', 'cannot quote a quantile with missing panes')
    running = Fraction()
    for cell in report['distribution']:
        fraction = cell['chance']
        running += Fraction(fraction['n'], fraction['d'])
        if running >= target:
            return {'count': cell['count'], 'cumulative': ratio(running), 'requested': ratio(target)}
    raise Rejected('projection', 'published probabilities do not close to one')


def compare_profiles(first, second):
    def tail(report, count):
        if count >= len(report['survivals']):
            return Fraction()
        chance = report['survivals'][count]['chance']
        return Fraction(chance['n'], chance['d'])

    changes = []
    maximum = max(len(first['survivals']), len(second['survivals']))
    for required in range(1, maximum):
        left, right = tail(first, required), tail(second, required)
        changes.append({'required': required, 'first': ratio(left), 'second': ratio(right), 'change': ratio(right - left)})
    return changes


def above_expected(report):
    exact_mean = Fraction(report['mean_count']['n'], report['mean_count']['d'])
    minimum = exact_mean.numerator // exact_mean.denominator + 1
    if minimum >= len(report['survivals']):
        return {'minimum': minimum, 'chance': ratio(Fraction())}
    return {'minimum': minimum, 'chance': report['survivals'][minimum]['chance']}
