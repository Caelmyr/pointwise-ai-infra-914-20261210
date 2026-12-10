import json

from ..coupons import Rack
from ..register import Rejected, encoded, found, identifier
from ..reserve import Stores
from ..yieldfit import Projections
from .forms import booking, calendar_entry, evaluate, hold_status, manual_note, read_order_card, request, work_stop


SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS bookings(id TEXT PRIMARY KEY,run TEXT REFERENCES runs(run),
       classroom TEXT,n INTEGER,d INTEGER)''',
    '''CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY,order_id TEXT UNIQUE REFERENCES bookings(id),
       body TEXT NOT NULL)''',
    'CREATE TABLE IF NOT EXISTS cancelled_plans(id TEXT PRIMARY KEY REFERENCES plans(id),reason TEXT NOT NULL)',
)


class Schedule:
    def __init__(self, db):
        self.db = db
        self.stores = Stores(db)
        self.rack = Rack(db)
        self.projections = Projections(db)

    def book(self, raw):
        item = booking(raw)
        self.rack.run(item['run'])
        chance = item['minimum_chance']
        self.db.execute('INSERT OR IGNORE INTO bookings VALUES(?,?,?,?,?)',
                        (item['order'], item['run'], item['classroom'], chance['n'], chance['d']))
        if self.order(item['order']) != item:
            raise Rejected('conflict', 'classroom booking already has different terms')
        return item

    def order(self, name):
        return read_order_card(found(self.db.execute('SELECT * FROM bookings WHERE id=?', (identifier(name),)),
                                     'classroom booking is absent'))

    def quote(self, raw):
        spec = request(raw)
        order = self.order(spec['order'])
        report = self.projections.active(spec['estimate'], order['run'])
        stock = self.stores.stock(spec['base'])
        spare = self.stores.spare_status(spec['spare']) if spec['spare'] else None
        return {'spec': spec, 'run': order['run'], 'projection_digest': report['input_digest'],
                'quoted': evaluate(order, report, stock, spare)}

    def schedule(self, raw, override=None):
        spec = request(raw)
        note = manual_note(override) if override is not None else None
        existing = self.db.execute('SELECT body FROM plans WHERE order_id=?', (spec['order'],)).fetchone()
        if existing:
            old = json.loads(existing['body'])
            if old['spec'] != spec or old['review_note'] != note:
                raise Rejected('booked', 'the class booking already has a different packing plan')
            return old
        body = self.quote(spec)
        if not body['quoted']['clears_floor'] and not note:
            raise Rejected('yield', 'nominal projection is below the queue threshold')
        if self.db.execute('SELECT 1 FROM plans WHERE id=?', (spec['plan'],)).fetchone():
            raise Rejected('conflict', 'packing plan identifier was already used')
        self.stores.hold(spec['plan'], spec['base'], spec['spare'])
        body['review_note'] = note
        self.db.execute('INSERT INTO plans VALUES(?,?,?)', (spec['plan'], spec['order'], encoded(body)))
        return body

    def plan(self, name):
        row = found(self.db.execute('SELECT body FROM plans WHERE id=?', (identifier(name),)), 'packing plan has not been scheduled')
        return json.loads(row['body'])

    def status(self, name):
        plan = self.plan(name)
        materials = self.db.execute('SELECT * FROM commitments WHERE plan=?', (name,)).fetchone()
        return {'plan': plan, 'materials': dict(materials) if materials else None,
                'state': hold_status(plan, materials), 'booking': self.order(plan['spec']['order'])}

    def work_card(self, name, max_visits):
        return work_stop(self.plan(name), max_visits)

    def queue(self, run):
        self.rack.run(run)
        records = self.db.execute('SELECT p.body FROM plans p JOIN bookings b ON p.order_id=b.id WHERE b.run=? ORDER BY p.id', (run,))
        return [json.loads(row['body']) for row in records]

    def cancel(self, name, reason):
        note = manual_note(reason)
        plan = self.plan(name)
        encoded_note = encoded(note)
        prior = self.db.execute('SELECT reason FROM cancelled_plans WHERE id=?', (name,)).fetchone()
        if prior:
            if prior['reason'] != encoded_note:
                raise Rejected('conflict', 'plan was cancelled with a different explanation')
        else:
            self.stores.release(plan['spec']['plan'])
            self.db.execute('INSERT INTO cancelled_plans VALUES(?,?)', (name, encoded_note))
        return {'plan': name, 'state': 'cancelled', 'note': note}

    def cancelled(self, name):
        row = self.db.execute('SELECT reason FROM cancelled_plans WHERE id=?', (identifier(name),)).fetchone()
        return json.loads(row['reason']) if row else None

    def class_roster(self, run):
        self.rack.run(run)
        rows = self.db.execute('''SELECT b.id AS booking,p.id AS plan FROM bookings b LEFT JOIN plans p ON p.order_id=b.id
                                  WHERE b.run=? ORDER BY b.id''', (run,))
        result = []
        for row in rows:
            status = self.status(row['plan'])['state'] if row['plan'] else None
            result.append(calendar_entry(self.order(row['booking']), status))
        return result

    def pending_material(self, run):
        expenses = []
        for snapshot in self.queue(run):
            name = snapshot['spec']['plan']
            status = self.status(name)['state']
            if status['state'] == 'held':
                expenses.append({'plan': name, 'base': status['base'], 'spare': status['spare'],
                                 'needed_fresh': snapshot['quoted']['needed_from_rack']})
        return {'run': run, 'waiting_for_material': expenses}
