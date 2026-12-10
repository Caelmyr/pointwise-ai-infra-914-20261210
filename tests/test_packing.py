from prismbench.register import Rejected
from workbench_case import BenchCase


class TestPacking(BenchCase):
    def test_qualified_layout_replay_has_identical_seal_and_one_charge(self):
        self.configure(wide=True)
        self.clear_two()
        first = self.call('pack', self.packed())
        self.assertEqual([slot['color'] for slot in first['windows']], ['amber', 'blue', 'rose'])
        self.reopen()
        self.assertEqual(first, self.call('pack', self.packed()))
        self.assertEqual(self.call('packing-totals', 'routine')['models'][0]['windows'], 3)
        self.assertEqual(self.call('stock', 'studio')['used'], 1)

    def test_late_inspection_cannot_complete_an_earlier_package(self):
        self.configure()
        self.clear_two()
        with self.assertRaisesRegex(Rejected, 'packing minute'):
            self.call('pack', self.packed(minute=11))
        self.assertEqual(self.call('stock', 'portable')['allocated'], 1)
        self.assertEqual(self.call('packed-ledger', 'routine'), [])

    def test_returned_pane_does_not_consume_reserved_stock(self):
        self.configure(wide=True)
        self.call('inspect-many', [self.signed(), self.signed('scan-b', result='returned')])
        with self.assertRaisesRegex(Rejected, 'failed pane'):
            self.call('pack', self.packed())
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'held')
        self.assertEqual(self.call('stock', 'studio')['used'], 0)

    def test_scan_reuse_cross_order_blocks_second_charge(self):
        self.configure()
        self.clear_two()
        first = self.call('pack', self.packed())
        self.book(order='after')
        self.call('schedule', self.proposal(wide=True, plan='second-plan', order='after'))
        with self.assertRaisesRegex(Rejected, 'already put in box'):
            self.call('pack', self.packed('another', plan='second-plan'))
        self.assertEqual(self.call('consumed-scan', 'routine', 'scan-a')['box'], first['request']['box'])
        self.assertEqual(self.call('stock', 'studio')['used'], 0)

    def test_actual_windows_follow_inspection_order_and_spare_witness(self):
        self.configure(wide=True)
        self.clear_two()
        self.call('pack', self.packed(scans=['scan-b', 'scan-a']))
        views = self.call('window-check', 'box-a', [3, 1])['inspection']
        self.assertEqual([row['source'] for row in views], ['certificate-a', 'scan-b'])
        evidence = self.call('assembly-evidence', 'box-a')
        self.assertEqual(evidence['sources']['certified-spare'][0]['pane'], 'spare-rose')
        self.assertEqual(self.call('rotation', 'box-a')['turns'][-1]['next'], 1)

    def test_removing_a_window_does_not_create_a_partial_box(self):
        self.configure()
        self.clear_two()
        with self.assertRaisesRegex(Rejected, 'every open base window'):
            self.call('pack', self.packed(scans=['scan-a']))
        self.assertFalse(self.call('instruction', 'plan-a')['already_packed'])
        self.assertEqual(self.call('benches', 'routine', 100)['packed'], [])

    def test_two_scans_of_one_physical_pane_cannot_fill_a_two_window_box(self):
        self.configure()
        # Both certified scans alias the same original pane-a.
        self.call('inspect-many', [self.signed(), self.signed('scan-a-return', minute=11)])
        with self.assertRaisesRegex(Rejected, 'same physical original'):
            self.call('pack', self.packed(scans=['scan-a', 'scan-a-return']))
        # No box is sealed and the reserved base stays held, never charged out.
        self.assertFalse(self.call('instruction', 'plan-a')['already_packed'])
        self.assertEqual(self.call('packed-ledger', 'routine'), [])
        self.assertEqual(self.call('stock', 'portable')['allocated'], 1)
        self.assertEqual(self.call('stock', 'portable')['used'], 0)
        self.assertEqual(self.call('consumed-scan', 'routine', 'scan-a')['box'], None)
        # The genuinely distinct second physical witness completes the box.
        self.call('inspect', self.signed('scan-b', minute=12))
        packed = self.call('pack', self.packed(scans=['scan-a', 'scan-b'], minute=20))
        self.assertEqual([row['pane'] for row in packed['windows']], ['pane-a', 'pane-b'])
        self.assertEqual(self.call('stock', 'portable')['used'], 1)

    def test_duplicate_physical_scan_attempt_on_wide_plan_keeps_spare_reserved(self):
        self.configure(wide=True)
        self.call('inspect-many', [self.signed(), self.signed('scan-a-return', minute=11)])
        with self.assertRaisesRegex(Rejected, 'same physical original'):
            self.call('pack', self.packed(scans=['scan-a', 'scan-a-return']))
        self.assertEqual(self.call('stock', 'studio')['allocated'], 1)
        self.assertEqual(self.call('stock', 'studio')['used'], 0)
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'held')
        self.assertEqual(self.call('packing-totals', 'routine')['packed'], 0)

    def test_assembled_plan_rejects_different_box_and_preserves_original(self):
        self.configure()
        self.clear_two()
        original = self.call('pack', self.packed())
        with self.assertRaisesRegex(Rejected, 'different assembly'):
            self.call('pack', self.packed(box='box-other'))
        self.assertEqual(self.call('for-plan', 'plan-a')['seal'], original['seal'])

    def test_unissued_plan_cannot_reserve_box_or_change_any_inventory(self):
        self.load()
        self.supplies()
        self.book()
        self.clear_two()
        with self.assertRaisesRegex(Rejected, 'has not been scheduled'):
            self.call('pack', self.packed())
        self.assertEqual(self.call('packing-totals', 'routine')['packed'], 0)
        self.assertEqual(self.call('stock', 'portable')['free'], 1)
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'available')
