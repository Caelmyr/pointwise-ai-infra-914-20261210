from fractions import Fraction

from prismbench.register import Rejected
from prismbench.rehearsal import workload
from prismbench.yieldfit import calculate
from workbench_case import BenchCase, scenario


class TestYieldFit(BenchCase):
    def test_exact_uniform_mass_and_risk_gate(self):
        output = self.load()
        mass = [Fraction(item['chance']['n'], item['chance']['d']) for item in output['distribution']]
        self.assertEqual(mass, [Fraction(k, 64) for k in [1, 9, 27, 27]])
        self.assertEqual(output['survivals'][2]['chance'], {'n': 27, 'd': 32})
        self.assertEqual(output['variance'], {'n': 9, 'd': 16})

    def test_zero_and_certain_opportunities_close_mass_without_dividing_by_failure(self):
        for p, chosen in [(Fraction(), 0), (Fraction(1), 9)]:
            values = calculate(workload(9, p), 9)['distribution']
            self.assertEqual(values[chosen]['chance'], {'n': 1, 'd': 1})
            self.assertEqual(sum(v['chance']['n'] for v in values), 1)

    def test_partial_snapshot_is_storeable_but_cannot_authorize(self):
        body = scenario()['racks'][0]
        self.call('open', body['book'])
        self.call('shard', body['shards'][0])
        snapshot = self.call('estimate', {'id': 'partial', 'run': 'routine'})
        self.assertFalse(snapshot['complete'])
        self.supplies()
        self.book()
        with self.assertRaisesRegex(Rejected, 'full pane roster'):
            self.call('quote', dict(self.proposal(), estimate='partial'))
        self.call('shard', body['shards'][1])
        with self.assertRaisesRegex(Rejected, 'older pane roster'):
            self.call('quote', dict(self.proposal(), estimate='partial'))

    def test_report_is_identical_under_repartition_and_repeated_aliases(self):
        original = self.load()
        rack = scenario()['racks'][0]
        from prismbench.workflow import BenchService

        self.desk = BenchService(self.path.with_name('repartition.sqlite'))
        self.call('open', rack['book'])
        groups = [value for part in rack['shards'] for value in part['slots'] if value]
        for index, row in enumerate(reversed(groups)):
            self.call('shard', {'run': 'routine', 'shard': f'piece-{index}', 'slots': [None, row]})
        self.assertEqual(self.call('estimate', rack['estimate']), original)

    def test_nominal_summary_exposes_nonuniform_roster_flags(self):
        main = self.load('showcase')
        other = self.load('even')
        self.assertEqual(main['mean_count'], other['mean_count'])
        self.assertNotEqual(main['is_uniform'], other['is_uniform'])
        # The item-wise law keeps each physical pane's own score: the mixed
        # showcase rack is not collapsed into the average 1/2 binomial.
        self.assertEqual(main['distribution'], [
            {'count': 0, 'chance': {'n': 9, 'd': 256}},
            {'count': 1, 'chance': {'n': 15, 'd': 64}},
            {'count': 2, 'chance': {'n': 59, 'd': 128}},
            {'count': 3, 'chance': {'n': 15, 'd': 64}},
            {'count': 4, 'chance': {'n': 9, 'd': 256}}])
        self.assertEqual(main['survivals'][2]['chance'], {'n': 187, 'd': 256})
        self.assertEqual(other['survivals'][2]['chance'], {'n': 11, 'd': 16})
        self.assertNotEqual(main['survivals'], other['survivals'])
        self.assertEqual(self.call('upside', 'showcase-estimate')['minimum'], 3)

    def test_showcase_distribution_is_stable_across_one_shard_shuffle_gaps_and_dupes(self):
        canonical = self.load('showcase')
        source = scenario('showcase')['racks'][0]
        rows = [value for part in source['shards'] for value in part['slots'] if value]
        forecast_keys = ('present', 'complete', 'mean_count', 'averaged_chance', 'nominal_chance',
                         'is_uniform', 'variance', 'method', 'distribution', 'survivals')

        def forecast(report):
            return {key: report[key] for key in forecast_keys}

        variants = {
            'show-one': [{'run': 'show-one', 'shard': 'single-piece', 'slots': rows}],
            'show-shuffle': [
                {'run': 'show-shuffle', 'shard': 'arrives-first', 'slots': [rows[4], None, rows[3]]},
                {'run': 'show-shuffle', 'shard': 'middle', 'slots': [rows[2], rows[0]]},
                {'run': 'show-shuffle', 'shard': 'arrives-last', 'slots': [None, rows[1]]}],
            'show-gaps': [
                {'run': 'show-gaps', 'shard': 'gap-north', 'slots': [None, rows[1], None, rows[0]]},
                {'run': 'show-gaps', 'shard': 'gap-south', 'slots': [rows[3], None, rows[2], None]},
                {'run': 'show-gaps', 'shard': 'last-partial', 'slots': [rows[4], None]}],
            'show-dup': [
                {'run': 'show-dup', 'shard': 'full-report', 'slots': rows},
                {'run': 'show-dup', 'shard': 'full-report', 'slots': rows},
                {'run': 'show-dup', 'shard': 'same-scan-again', 'slots': [rows[0]]},
                {'run': 'show-dup', 'shard': 'alias-again', 'slots': [rows[4]]}],
        }
        from prismbench.workflow import BenchService

        self.desk = BenchService(self.path.with_name('variants.sqlite'))
        for run, shards in variants.items():
            self.call('open', {'run': run, 'title': '变体试架', 'expected': 4})
            for shard in shards:
                self.call('shard', shard)
            report = self.call('estimate', {'id': run + '-estimate', 'run': run})
            self.assertEqual(report['present'], 4)
            self.assertTrue(report['complete'])
            self.assertEqual(forecast(report), forecast(canonical))
            self.assertEqual(self.call('aliases', run, 'pane-a')['scans'],
                             ['scan-a', 'scan-a-return'])
        self.assertEqual(self.call('layout', 'show-gaps')['padding'], 5)

    def test_exact_interval_and_percentile_have_defined_edges(self):
        self.load()
        interval = self.call('interval', 'routine-estimate', 2, 3)
        self.assertEqual(interval['chance'], {'n': 27, 'd': 32})
        self.assertEqual(self.call('percentile', 'routine-estimate', {'n': 1, 'd': 1})['count'], 3)
        with self.assertRaisesRegex(Rejected, 'outside'):
            self.call('interval', 'routine-estimate', 3, 2)

    def test_no_evidence_never_passes_a_gate_even_at_zero_floor(self):
        self.call('open', {'run': 'empty', 'title': '空盘', 'expected': 4})
        self.call('estimate', {'id': 'empty-estimate', 'run': 'empty'})
        result = self.call('qualified', 'empty-estimate', 3, {'n': 0, 'd': 1})
        self.assertEqual(result['qualified_fresh'], 0)

    def test_maximum_rack_and_tiny_odds_preserve_exact_tail_mass(self):
        n = 128
        chance = Fraction(1, 9973)
        calculated = calculate(workload(n, chance), n)
        expected_tail = 1 - (1 - chance) ** n
        self.assertEqual(calculated['survivals'][1]['chance'], {'n': expected_tail.numerator, 'd': expected_tail.denominator})
        self.assertEqual(calculated['mean_count'], {'n': 128, 'd': 9973})
        self.assertEqual(calculated['survivals'][0]['chance'], {'n': 1, 'd': 1})

    def test_estimate_compares_different_rack_sizes_without_truncating_tail(self):
        self.load('routine')
        self.load('even')
        output = self.call('tail-comparison', 'routine-estimate', 'even-estimate')
        self.assertEqual(output['at_least'][-1], {'required': 4, 'first': {'n': 0, 'd': 1},
                                                  'second': {'n': 1, 'd': 16}, 'change': {'n': 1, 'd': 16}})
