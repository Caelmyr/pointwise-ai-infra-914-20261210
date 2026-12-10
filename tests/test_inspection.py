from prismbench.register import Rejected
from workbench_case import BenchCase


class TestInspection(BenchCase):
    def test_scan_replay_preserves_original_witness(self):
        self.load()
        first = self.call('inspect', self.signed())
        self.reopen()
        self.assertEqual(self.call('inspect', self.signed()), first)
        with self.assertRaisesRegex(Rejected, 'first certified'):
            self.call('inspect', self.signed(result='returned'))
        self.assertEqual(self.call('passes', 'routine')['passing_scans'][0]['pane'], 'pane-a')

    def test_unknown_scan_rolls_back_an_entire_upload(self):
        self.load()
        with self.assertRaisesRegex(Rejected, 'was not received'):
            self.call('inspect-many', [self.signed(), self.signed('scan-zz')])
        self.assertEqual(self.call('inspection-log', 'routine')['received'], 0)

    def test_as_of_scope_excludes_future_optical_report(self):
        self.load()
        self.call('inspect', self.signed('scan-a-return', 'returned', 90))
        self.call('inspect', self.signed(minute=10))
        self.assertEqual(self.call('probe', 'routine', 'pane-a', 89)['status'], 'clear')
        self.assertEqual(self.call('probe', 'routine', 'pane-a', 90)['status'], 'conflicted')
        self.assertEqual(self.call('return-queue', 'routine', 89)['returns_for_the_rack'], [])

    def test_no_observation_is_explicit(self):
        self.load()
        self.assertEqual(self.call('probe', 'routine', 'pane-b', 25)['status'], 'waiting')
        self.assertEqual(self.call('open-tests', 'routine')['untested'], ['pane-a', 'pane-b', 'pane-c'])

    def test_inspection_reporting_preserves_each_station(self):
        self.load()
        self.call('inspect-many', [self.signed(), self.signed('scan-b', 'returned', 9, 'lu')])
        stations = self.call('station-load', 'routine')['stations']
        self.assertEqual([row['operator'] for row in stations], ['lin', 'lu'])
        self.assertEqual(self.call('inspector-progress', 'routine', 'lu')['outcomes']['returned'], 1)
        self.assertEqual(self.call('reconcile', 'routine', 9, 9)['physical_outcomes'], {'pane-b': ['returned']})

    def test_test_slip_reports_original_physical_scan(self):
        self.load()
        self.call('inspect', self.signed())
        result = self.call('test-slip', 'routine', 'scan-a')
        self.assertEqual(result['at_this_minute'], 'clear')
        self.assertEqual(result['csv'], '"routine","scan-a","pane-a","lin","10","clear"\n')

    def test_candidate_roster_uses_physical_pane_scope(self):
        self.load()
        self.call('inspect-many', [self.signed(), self.signed('scan-a-return', minute=11), self.signed('scan-b', minute=15)])
        pool = self.call('candidates', 'routine', 12)['clear_panes']
        self.assertEqual(len(pool), 1)
        self.assertEqual(pool[0]['scans'], ['scan-a', 'scan-a-return'])
