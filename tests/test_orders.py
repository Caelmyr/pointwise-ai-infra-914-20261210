from concurrent.futures import ThreadPoolExecutor

from prismbench.register import Rejected
from workbench_case import BenchCase


class TestOrders(BenchCase):
    def test_quote_models_two_fresh_panes_for_three_window_plan(self):
        self.load()
        self.supplies()
        self.book()
        quote = self.call('quote', self.proposal(wide=True))
        self.assertEqual(quote['quoted']['windows'], 3)
        self.assertEqual(quote['quoted']['needed_from_rack'], 2)
        self.assertEqual(quote['quoted']['modeled_tail'], {'n': 27, 'd': 32})
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'available')

    def test_gate_refuses_nominal_deficit_until_staff_note(self):
        self.load('showcase')
        self.supplies()
        self.book('showcase')
        command = self.proposal('showcase', wide=True)
        self.assertEqual(self.call('quote', command)['quoted']['recommendation'], 'hold')
        with self.assertRaisesRegex(Rejected, 'below the queue'):
            self.call('schedule', command)
        self.assertEqual(self.call('spare-status', 'demonstrator')['status'], 'available')
        authority = {'worker': 'lin', 'reason': '教具台主管人工指定验片设计'}
        self.assertEqual(self.call('schedule', command, authority)['review_note'], authority)
        self.assertEqual(self.call('pending-material', 'showcase')['waiting_for_material'][0]['needed_fresh'], 2)

    def test_signed_plan_replay_keeps_one_reservation(self):
        initial = self.configure(wide=True)
        self.reopen()
        self.assertEqual(self.call('schedule', self.proposal(wide=True)), initial)
        self.assertEqual(self.call('stock', 'studio')['allocated'], 1)
        self.assertEqual(self.call('work-card', 'plan-a', 1)['required'], 1)

    def test_cancelled_plan_cannot_be_assembled(self):
        self.configure()
        note = {'worker': 'lin', 'reason': '调整课堂'}
        self.call('cancel', 'plan-a', note)
        self.reopen()
        self.assertEqual(self.call('status', 'plan-a')['state']['state'], 'cancelled')
        self.assertEqual(self.call('cancelled', 'plan-a'), note)
        self.clear_two()
        with self.assertRaisesRegex(Rejected, 'not held'):
            self.call('pack', self.packed())

    def test_one_classroom_accepts_one_of_two_concurrent_bases(self):
        self.load()
        self.supplies()
        self.book()
        plans = [self.proposal(wide=True, plan='plan-wide'), self.proposal(plan='plan-small')]

        def propose(value):
            try:
                return self.call('schedule', value)['spec']['base']
            except Rejected as error:
                return error.reason

        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = set(workers.map(propose, plans))
        self.assertIn('booked', outcomes)
        self.assertEqual(len(self.call('queue', 'routine')), 1)
        self.assertEqual(sum(row['allocated'] for row in self.call('materials')['bases']), 1)

    def test_cross_run_forecast_has_no_ordering_permission(self):
        self.load()
        self.load('even')
        self.supplies()
        self.book()
        with self.assertRaisesRegex(Rejected, 'different or older'):
            self.call('schedule', self.proposal('even'))

    def test_room_book_lists_unscheduled_and_reserved_orders(self):
        self.configure()
        self.book(order='waiting')
        rows = {item['order']: item for item in self.call('classes', 'routine')}
        self.assertEqual(rows['waiting']['state'], 'awaiting')
        self.assertEqual(rows['workshop']['state'], 'held')
