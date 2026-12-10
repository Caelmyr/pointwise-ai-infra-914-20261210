from prismbench.register import Rejected
from workbench_case import BenchCase


class TestViewing(BenchCase):
    def delivered(self, wide=False):
        self.configure(wide)
        self.clear_two()
        packed = self.call('pack', self.packed())
        return self.call('pickup', self.picked(packed))

    def test_three_window_cycle_tracks_spare_and_wraps(self):
        receipt = self.delivered(wide=True)
        self.reopen()
        series = self.call('series', 'box-a', 'lu', 2, 4)['views']
        self.assertEqual([view['slot'] for view in series], [2, 3, 1, 2])
        self.assertEqual(series[1]['window']['kind'], 'certified-spare')
        self.assertEqual(self.call('receipt', 'box-a'), receipt)

    def test_two_window_box_has_no_third_window(self):
        self.delivered()
        with self.assertRaisesRegex(Rejected, 'outside 1..2'):
            self.call('view', 'box-a', 'lu', 3)
        self.assertEqual(self.call('available-slots', 'box-a', 'lu')['slots'], [1, 2])
        self.assertEqual(self.call('lesson-materials', 'box-a', 'lu')['reserve_views'], [])

    def test_printed_seal_must_match_and_pickup_must_follow_packing(self):
        self.configure()
        self.clear_two()
        packed = self.call('pack', self.packed())
        with self.assertRaisesRegex(Rejected, 'does not identify'):
            self.call('pickup', dict(self.picked(packed), seal='f' * 64))
        with self.assertRaisesRegex(Rejected, 'after assembly'):
            self.call('pickup', self.picked(packed, minute=19))
        self.assertIsNone(self.call('custody', 'box-a')['picked_up_by'])

    def test_nonholder_cannot_open_received_box(self):
        self.delivered()
        with self.assertRaisesRegex(Rejected, 'teacher on'):
            self.call('view', 'box-a', 'visiting', 1)
        self.assertEqual(self.call('find-color', 'box-a', 'lu', 'blue')['windows'], [2])

    def test_pickup_replay_preserves_one_receipt_and_owner(self):
        primary = self.delivered(wide=True)
        packed = self.call('sealed', 'box-a')
        self.assertEqual(self.call('pickup', self.picked(packed)), primary)
        with self.assertRaisesRegex(Rejected, 'already in the hands'):
            self.call('pickup', self.picked(packed, teacher='visiting'))
        self.assertEqual(self.call('attendance', 'lu', 0, 50)['windows_total'], 3)

    def test_class_card_print_and_source_match_real_window(self):
        receipt = self.delivered(wide=True)
        physical = self.call('optical-path', 'box-a', 'lu', 3)
        self.assertEqual(physical['physical'], 'spare-rose')
        card = self.call('class-card', 'box-a', 'lu')
        self.assertIn('3: rose (spare-rose)', card['print_text'])
        self.assertEqual(card['seal'], receipt['seal'])

    def test_handoff_lists_only_boxes_already_delivered(self):
        self.delivered(wide=True)
        self.assertEqual(self.call('signed-out', 22)['picked_up'], [])
        self.assertEqual(self.call('signed-out', 23)['picked_up'][0]['windows'], 3)
        counts = self.call('class-stats', 'lu', 23, 31)['views_by_kind']
        self.assertEqual(counts, {'run': 2, 'certified-spare': 1})
