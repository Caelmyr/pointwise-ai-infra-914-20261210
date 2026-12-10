import hashlib
import json
from fractions import Fraction

from ..coupons import Rack
from ..register import Rejected, encoded, found, identifier, probability, ratio, shape
from .moments import (above_expected, compare_profiles, interval, item_distribution,
                      percentile, plan_lines, spread, tails, total_expected)


SCHEMA = ('''CREATE TABLE IF NOT EXISTS projections(id TEXT PRIMARY KEY,run TEXT REFERENCES runs(run),
              input_digest TEXT NOT NULL,body TEXT NOT NULL)''',)


def inputs(panes):
    canonical = [(row['pane'], row['color'], row['opportunity']) for row in panes]
    return hashlib.sha256(encoded(canonical).encode()).hexdigest()


def calculate(panes, expected_count):
    # The roster already holds one row per physical original (scan aliases are
    # merged under their pane and empty slots are absent), so each row is one
    # independent trial with its own scored opportunity.
    opportunities = [Fraction(item['opportunity']['n'], item['opportunity']['d']) for item in panes]
    expectation, center, is_uniform = total_expected(panes)
    bins = item_distribution(opportunities)
    return {'present': len(panes), 'required_observations': expected_count,
            'complete': len(panes) == expected_count,
            'mean_count': ratio(expectation),
            # The old desk averaged the opportunities and assumed one uniform
            # binomial; retain that proxy only as a labelled comparison field.
            'averaged_chance': ratio(center), 'nominal_chance': ratio(center),
            'is_uniform': is_uniform,
            'variance': ratio(spread(bins)), 'method': 'shard-itemwise',
            'distribution': [{'count': j, 'chance': ratio(value)} for j, value in enumerate(bins)],
            'survivals': tails(bins)}


class Projections:
    def __init__(self, db):
        self.db = db
        self.rack = Rack(db)

    def estimate(self, req):
        shape(req, 'id', 'run')
        name = identifier(req['id'])
        run = self.rack.run(req['run'])
        panes = self.rack.panes(run['run'])
        digest = inputs(panes)
        report = {'id': name, 'run': run['run'], 'input_digest': digest, **calculate(panes, run['expected'])}
        self.db.execute('INSERT OR IGNORE INTO projections VALUES(?,?,?,?)', (name, run['run'], digest, encoded(report)))
        if self.saved(name) != report:
            raise Rejected('conflict', 'estimate number already binds different evidence')
        return report

    def saved(self, name):
        row = found(self.db.execute('SELECT body FROM projections WHERE id=?', (identifier(name),)), 'estimate not filed')
        return json.loads(row['body'])

    def recent(self, run):
        self.rack.run(run)
        return [json.loads(row['body']) for row in self.db.execute('SELECT body FROM projections WHERE run=? ORDER BY id', (run,))]

    def active(self, name, run):
        current = self.saved(name)
        panes = self.rack.panes(run)
        if current['run'] != run or current['input_digest'] != inputs(panes):
            raise Rejected('projection', 'estimate is for a different or older pane roster')
        if not current['complete']:
            raise Rejected('projection', 'wait for the full pane roster before using this estimate')
        return current

    def acceptance(self, name, maximum, minimum_chance):
        report = self.saved(name)
        floor = probability(minimum_chance)
        return {'estimate': name, 'floor': ratio(floor), 'requirements': plan_lines(report, maximum, floor)}

    def between(self, name, low, high):
        return {'estimate': name, **interval(self.saved(name), low, high)}

    def probability_on(self, name, minimum):
        report = self.saved(name)
        chances = self.acceptance(name, minimum, {'n': 0, 'd': 1})['requirements'][-1]['chance']
        return {'estimate': name, 'ready': report['complete'], 'minimum': minimum, 'chance': chances}

    def percentile(self, name, chance):
        return {'estimate': name, **percentile(self.saved(name), probability(chance))}

    def compare(self, left, right):
        report_a, report_b = self.saved(left), self.saved(right)
        if not report_a['complete'] or not report_b['complete']:
            raise Rejected('projection', 'both rosters must be complete before comparing chances')
        return {'estimates': [left, right], 'at_least': compare_profiles(report_a, report_b)}

    def guaranteed(self, name, requested, floor):
        ranges = self.acceptance(name, requested, floor)
        return {'estimate': name, 'maximum': requested,
                'qualified_fresh': max((row['required'] for row in ranges['requirements'] if row['above_floor']), default=0)}

    def upside(self, name):
        return {'estimate': name, **above_expected(self.saved(name))}

    def means(self, run):
        return [{'id': row['id'], 'present': row['present'], 'complete': row['complete'], 'mean': row['mean_count']}
                for row in self.recent(run)]
