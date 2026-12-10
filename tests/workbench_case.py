import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from prismbench.rehearsal import receive
from prismbench.workflow import BenchService

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures'


def scenario(name='routine'):
    return json.loads((FIXTURES / (name + '.json')).read_bytes())


class BenchCase(TestCase):
    def setUp(self):
        place = TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.path = Path(place.name) / 'kits.sqlite'
        self.reopen()

    def reopen(self):
        self.desk = BenchService(self.path)

    def call(self, action, *args):
        return self.desk.execute(action, list(args))

    def load(self, run='routine'):
        return receive(self.desk, scenario(run))[run]

    def supplies(self):
        options = [('portable', 2), ('studio', 3)]
        for name, size in options:
            self.call('base', {'base': name, 'label': name, 'windows': size, 'quantity': 1})
        self.call('spare', {'spare': 'demonstrator', 'color': 'rose', 'witness': 'certificate-a', 'glass': 'spare-rose'})

    def book(self, run='routine', floor=(7, 10), order='workshop'):
        return self.call('booking', {'order': order, 'run': run, 'classroom': '彩窗一桌',
                                     'minimum_chance': {'n': floor[0], 'd': floor[1]}})

    def proposal(self, run='routine', wide=False, plan='plan-a', order='workshop'):
        return {'plan': plan, 'order': order, 'estimate': f'{run}-estimate',
                'base': 'studio' if wide else 'portable', 'spare': 'demonstrator' if wide else None}

    def configure(self, wide=False):
        self.load()
        self.supplies()
        self.book()
        return self.call('schedule', self.proposal(wide=wide))

    def signed(self, scan='scan-a', result='clear', minute=10, operator='lin', run='routine'):
        return {'run': run, 'scan': scan, 'operator': operator, 'minute': minute, 'result': result}

    def clear_two(self):
        self.call('inspect-many', [self.signed(), self.signed('scan-b', minute=12)])

    def packed(self, box='box-a', scans=None, plan='plan-a', minute=20):
        return {'plan': plan, 'box': box, 'scans': scans if scans is not None else ['scan-a', 'scan-b'],
                'minute': minute, 'packer': 'xu'}

    def picked(self, box, teacher='lu', minute=23):
        return {'box': box['request']['box'], 'seal': box['seal'], 'teacher': teacher, 'minute': minute}
