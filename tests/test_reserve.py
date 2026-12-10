from prismbench.register import Rejected
from workbench_case import BenchCase


class TestReserve(BenchCase):
    def test_signed_spare_certificate_tracks_actual_physical_pane(self):
        self.supplies()
        source = self.call('spare-status', 'demonstrator')
        self.assertEqual(source['witness'], 'certificate-a')
        with self.assertRaisesRegex(Rejected, 'another code'):
            self.call('spare', {'spare': 'other', 'color': 'rose', 'witness': 'certificate-b', 'glass': 'spare-rose'})

    def test_physical_materials_reserved_then_charged(self):
        self.configure(wide=True)
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'held')
        self.assertEqual(self.call('stock', 'studio')['used'], 0)
        self.clear_two()
        self.call('pack', self.packed())
        self.reopen()
        reserve = self.call('spare-trail', 'demonstrator')
        self.assertEqual(reserve['assigned']['plan'], 'plan-a')
        self.assertEqual(reserve['spare']['status'], 'used')
        self.assertEqual(self.call('stock-totals', 3)['used'], 1)

    def test_stock_adjustment_replay_does_not_duplicate_inventory(self):
        self.supplies()
        move = {'ticket': 'delivery-may', 'base': 'portable', 'delta': 3, 'clerk': 'lin'}
        initial = self.call('adjust', move)
        self.reopen()
        self.assertEqual(self.call('adjust', move), initial)
        self.assertEqual(self.call('moves', 'portable')['stock']['free'], 4)
        with self.assertRaisesRegex(Rejected, 'other details'):
            self.call('adjust', dict(move, delta=4))

    def test_removal_cannot_take_a_held_base(self):
        self.configure()
        with self.assertRaisesRegex(Rejected, 'committed'):
            self.call('adjust', {'ticket': 'teardown', 'base': 'portable', 'delta': -1, 'clerk': 'lin'})
        self.assertEqual(self.call('stock', 'portable')['allocated'], 1)
        self.assertEqual(self.call('base-shortage', 'portable', 2)['short_by'], 2)

    def test_second_order_cannot_get_a_held_spare_even_with_fresh_stock(self):
        self.configure(wide=True)
        self.call('adjust', {'ticket': 'delivery-late', 'base': 'studio', 'delta': 1, 'clerk': 'lin'})
        self.book(order='secondary')
        with self.assertRaisesRegex(Rejected, 'no longer free'):
            self.call('schedule', self.proposal(wide=True, plan='other-plan', order='secondary'))
        self.assertEqual(self.call('stock', 'studio')['free'], 1)

    def test_free_options_filter_shape_and_certified_color(self):
        self.configure(wide=True)
        self.assertEqual(self.call('models', 3, False)['bases'], [])
        self.assertEqual([model['base'] for model in self.call('models', 3, True)['bases']], ['studio'])
        self.assertEqual(self.call('free-spares', 'rose'), [])
        self.assertEqual(self.call('models', 2, False)['bases'][0]['free'], 1)

    def test_returning_unused_material_unlocks_base_and_spare_atomically(self):
        self.configure(wide=True)
        self.call('cancel', 'plan-a', {'worker': 'lin', 'reason': '课程更换'})
        self.assertEqual(self.call('stock', 'studio')['free'], 1)
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'available')
        self.assertIsNone(self.call('spare-trail', 'demonstrator')['assigned'])

    def test_goods_already_used_fail_to_return_to_current_stock(self):
        self.configure(wide=True)
        self.clear_two()
        self.call('pack', self.packed())
        with self.assertRaisesRegex(Rejected, 'cannot return'):
            self.call('cancel', 'plan-a', {'worker': 'lin', 'reason': '教师已取'})
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'used')
        self.assertEqual(self.call('pending-material', 'routine')['waiting_for_material'], [])
