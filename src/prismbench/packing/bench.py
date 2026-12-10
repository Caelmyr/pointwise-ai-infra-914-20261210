import json

from ..inspection import LightDesk
from ..orders import Schedule
from ..register import Rejected, bounded, encoded, found, identifier
from ..reserve import Stores, fit
from .pattern import arrange, crate_counts, match_windows, paper_map, print_insert, rotation_card, seal, submission, validate_seal


SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS boxes(id TEXT PRIMARY KEY,plan TEXT UNIQUE REFERENCES plans(id),
       body TEXT NOT NULL)''',
    'CREATE INDEX IF NOT EXISTS box_by_plan ON boxes(plan)',
    '''CREATE TABLE IF NOT EXISTS assembly_scan(run TEXT,scan TEXT,box TEXT REFERENCES boxes(id),
       PRIMARY KEY(run,scan), FOREIGN KEY(run,scan) REFERENCES tests(run,scan))''',
)


class Assembly:
    def __init__(self, db):
        self.db = db
        self.inspection = LightDesk(db)
        self.schedule = Schedule(db)
        self.stores = Stores(db)

    def assemble(self, value):
        request = submission(value)
        previous = self.db.execute('SELECT body FROM boxes WHERE plan=? OR id=?', (request['plan'], request['box'])).fetchall()
        if previous:
            if len(previous) != 1:
                raise Rejected('packed', 'the box number already belongs to another packing plan')
            past = validate_seal(json.loads(previous[0]['body']))
            if past['request'] != request:
                raise Rejected('packed', 'the box or its plan already has a different assembly record')
            return past
        plan = self.schedule.plan(request['plan'])
        kit = self.stores.base(plan['spec']['base'])
        spare = self.stores.spare(plan['spec']['spare']) if plan['spec']['spare'] else None
        passed = self.inspection.passing(plan['run'], request['scans'])
        if any(row['minute'] > request['minute'] for row in passed):
            raise Rejected('minute', 'a pane was not cleared by the actual packing minute')
        physical_panes = [row['pane'] for row in passed]
        if len(set(physical_panes)) != len(physical_panes):
            raise Rejected('duplicate-pane',
                           'two scan records resolve to the same physical original; one pane fills one window')
        fit(kit, physical_panes, spare)
        for item in passed:
            visited = self.db.execute('SELECT box FROM assembly_scan WHERE run=? AND scan=?', (plan['run'], item['scan'])).fetchone()
            if visited:
                raise Rejected('packed', f"scan was already put in box {visited['box']}")
        body = seal(request, plan, arrange(passed, spare))
        self.stores.charge(request['plan'])
        self.db.execute('INSERT INTO boxes VALUES(?,?,?)', (request['box'], request['plan'], encoded(body)))
        for row in passed:
            self.db.execute('INSERT INTO assembly_scan VALUES(?,?,?)', (plan['run'], row['scan'], request['box']))
        return body

    def read(self, name):
        row = found(self.db.execute('SELECT body FROM boxes WHERE id=?', (identifier(name),)), 'box is not sealed')
        return validate_seal(json.loads(row['body']))

    def instruction(self, plan):
        stored = self.schedule.plan(plan)
        return {'plan': plan, 'base': stored['spec']['base'], 'reserved_spare': stored['spec']['spare'],
                'fresh_windows': stored['quoted']['needed_from_rack'],
                'already_packed': self.db.execute('SELECT 1 FROM boxes WHERE plan=?', (plan,)).fetchone() is not None}

    def label(self, box):
        packet = self.read(box)
        return {'box': box, 'insert': print_insert(packet), 'seal': packet['seal']}

    def packed_for(self, plan):
        row = found(self.db.execute('SELECT id FROM boxes WHERE plan=?', (identifier(plan),)), 'plan has no packed box')
        return self.read(row['id'])

    def ledger(self, run):
        self.inspection.rack.run(run)
        stored = self.db.execute('''SELECT b.body FROM boxes b JOIN plans p ON p.id=b.plan
                   JOIN bookings o ON o.id=p.order_id WHERE o.run=? ORDER BY b.id''', (run,))
        return [validate_seal(json.loads(row['body'])) for row in stored]

    def check_slots(self, name, slots):
        package = self.read(name)
        return {'box': name, 'seal': package['seal'], 'inspection': match_windows(package, slots)}

    def assembly_evidence(self, name):
        packed = self.read(name)
        spec = self.stores.commitment(packed['request']['plan'])
        return paper_map(packed, spec)

    def totals(self, run):
        boxes = self.ledger(run)
        return {'run': run, 'packed': len(boxes), 'models': crate_counts(boxes)}

    def benches(self, run, cutoff):
        tick = bounded(cutoff, 0, 1000000)
        checked = []
        for packet in self.ledger(run):
            order = packet['request']
            if order['minute'] <= tick:
                checked.append({'box': order['box'], 'packer': order['packer'], 'minute': order['minute']})
        return {'run': run, 'as_of': tick, 'packed': sorted(checked, key=lambda row: (row['minute'], row['box']))}

    def rotations(self, box):
        return rotation_card(self.read(box))

    def consumed_scan(self, run, scan):
        self.inspection.rack.belongs(run, scan)
        entry = self.db.execute('SELECT box FROM assembly_scan WHERE run=? AND scan=?', (run, scan)).fetchone()
        return {'run': run, 'scan': scan, 'box': entry['box'] if entry else None}
