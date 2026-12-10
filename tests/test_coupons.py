from prismbench.register import Rejected
from workbench_case import BenchCase, scenario


class TestCoupons(BenchCase):
    def test_roster_counts_panes_not_aliases_or_padding(self):
        result = self.load('showcase')
        self.assertEqual(result['present'], 4)
        alias = self.call('aliases', 'showcase', 'pane-a')
        self.assertEqual(alias['scans'], ['scan-a', 'scan-a-return'])
        layout = self.call('layout', 'showcase')
        self.assertEqual(layout['padding'], 3)
        self.assertEqual(layout['capacity'], 8)

    def test_duplicate_replay_preserves_audit_extent(self):
        self.load()
        equipment = scenario()['racks'][0]['shards'][0]
        original = self.call('shard-detail', 'routine', 'north')
        equipment['slots'].reverse()
        self.assertEqual(self.call('shard', equipment), original)
        self.assertEqual(self.call('layout', 'routine')['count'], 3)

    def test_conflicting_physical_observation_rolls_back_other_rows(self):
        source = scenario()['racks'][0]
        self.call('open', source['book'])
        self.call('shard', source['shards'][0])
        wrong = dict(source['shards'][0]['slots'][0], opportunity={'n': 1, 'd': 8}, scan='zz-last')
        extra = dict(source['shards'][0]['slots'][0], pane='pane-other', scan='scan-new')
        with self.assertRaisesRegex(Rejected, 'conflicting attributes'):
            self.call('shard', {'run': 'routine', 'shard': 'bad', 'slots': [extra, wrong]})
        self.assertEqual(self.call('rack', 'routine')['present'], 2)
        self.assertEqual(self.call('layout', 'routine')['count'], 1)

    def test_same_scan_cannot_resolve_to_two_panes(self):
        self.load()
        wrong = dict(scenario()['racks'][0]['shards'][0]['slots'][0], pane='pane-b', color='blue')
        with self.assertRaisesRegex(Rejected, 'two physical'):
            self.call('shard', {'run': 'routine', 'shard': 'bad', 'slots': [wrong]})
        self.assertEqual(self.call('aliases', 'routine', 'pane-b')['scans'], ['scan-b'])

    def test_singleton_tail_page_keeps_global_order(self):
        self.load()
        start = self.call('rack-page', 'routine', None, 2)
        end = self.call('rack-page', 'routine', start['next'], 2)
        self.assertEqual([row['pane'] for row in start['items'] + end['items']], ['pane-a', 'pane-b', 'pane-c'])
        self.assertEqual(end['left'], 0)
        self.assertIsNone(end['next'])

    def test_empty_padding_arrival_keeps_an_empty_rack(self):
        self.call('open', {'run': 'empty', 'title': '空盘', 'expected': 4})
        self.call('shard', {'run': 'empty', 'shard': 'tail', 'slots': [None]})
        self.assertEqual(self.call('layout', 'empty')['padding'], 1)
        self.assertEqual(self.call('rack', 'empty')['awaiting'], 4)

    def test_cross_run_comparison_checks_each_pane_odds(self):
        self.load('even')
        self.load('showcase')
        comparison = self.call('rack-comparison', 'even', 'showcase')
        self.assertEqual(comparison['left_only'], [])
        self.assertFalse(any(item['same_opportunity'] for item in comparison['common']))
        self.assertTrue(all(item['same_color'] for item in comparison['common']))
