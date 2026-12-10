from ..coupons import color as check_color
from ..register import Rejected, bounded, found, identifier
from .material import base, certified, movement, related_parts, spare_view, stock_view


SCHEMA = (
    'CREATE TABLE IF NOT EXISTS bases(base TEXT PRIMARY KEY,label TEXT,windows INTEGER,quantity INTEGER)',
    'CREATE TABLE IF NOT EXISTS extras(spare TEXT PRIMARY KEY,color TEXT,witness TEXT,glass TEXT UNIQUE)',
    '''CREATE TABLE IF NOT EXISTS commitments(plan TEXT PRIMARY KEY,base TEXT REFERENCES bases(base),
        spare TEXT UNIQUE REFERENCES extras(spare),state TEXT CHECK(state IN ('held','used')))''',
    '''CREATE TABLE IF NOT EXISTS stock_moves(ticket TEXT PRIMARY KEY,base TEXT REFERENCES bases(base),
        delta INTEGER,clerk TEXT)''',
)


class Stores:
    def __init__(self, db):
        self.db = db

    def file_base(self, raw):
        item = base(raw)
        self.db.execute('INSERT OR IGNORE INTO bases VALUES (:base,:label,:windows,:quantity)', item)
        if self.base(item['base']) != item:
            raise Rejected('conflict', 'base card already holds different dimensions or stock')
        return self.stock(item['base'])

    def file_spare(self, raw):
        item = certified(raw)
        peer = self.db.execute('SELECT spare FROM extras WHERE glass=?', (item['glass'],)).fetchone()
        if peer and peer['spare'] != item['spare']:
            raise Rejected('conflict', 'the physical spare is already certified under another code')
        self.db.execute('INSERT OR IGNORE INTO extras VALUES (:spare,:color,:witness,:glass)', item)
        if self.spare(item['spare']) != item:
            raise Rejected('conflict', 'spare card has different physical evidence')
        return self.spare_status(item['spare'])

    def base(self, name):
        return dict(found(self.db.execute('SELECT * FROM bases WHERE base=?', (identifier(name),)), 'base has not been stocked'))

    def spare(self, name):
        return dict(found(self.db.execute('SELECT * FROM extras WHERE spare=?', (identifier(name),)), 'spare has not been certified'))

    def spare_status(self, name):
        row = self.spare(name)
        status = self.db.execute('SELECT state FROM commitments WHERE spare=?', (name,)).fetchone()
        return spare_view(row, status['state'] if status else 'available')

    def stock(self, name):
        row = self.base(name)
        movements = self.db.execute('SELECT COALESCE(SUM(delta),0) FROM stock_moves WHERE base=?', (name,)).fetchone()[0]
        row['quantity'] += movements
        counts = dict(self.db.execute('SELECT state,COUNT(*) FROM commitments WHERE base=? GROUP BY state', (name,)))
        return stock_view(row, counts.get('held', 0), counts.get('used', 0))

    def hold(self, plan, base, spare):
        if self.stock(base)['free'] <= 0:
            raise Rejected('stock', 'there is no free base of the specified model')
        if spare is not None and self.spare_status(spare)['status'] != 'available':
            raise Rejected('stock', 'that certified spare is no longer free')
        self.db.execute('INSERT INTO commitments VALUES(?,?,?,?)', (plan, base, spare, 'held'))
        return self.commitment(plan)

    def commitment(self, plan):
        return dict(found(self.db.execute('SELECT * FROM commitments WHERE plan=?', (identifier(plan),)), 'materials are not held'))

    def charge(self, plan):
        row = self.commitment(plan)
        if row['state'] != 'held':
            raise Rejected('stock', 'physical supplies have already left the rack')
        self.db.execute("UPDATE commitments SET state='used' WHERE plan=?", (plan,))
        return self.commitment(plan)

    def materials(self):
        models = [entry['base'] for entry in self.db.execute('SELECT base FROM bases ORDER BY base')]
        spares = [entry['spare'] for entry in self.db.execute('SELECT spare FROM extras ORDER BY spare')]
        return {'bases': [self.stock(model) for model in models], 'spares': [self.spare_status(spare) for spare in spares]}

    def available_spares(self, color=None):
        shade = check_color(color) if color is not None else None
        return [row for row in self.materials()['spares'] if row['status'] == 'available' and (shade is None or row['color'] == shade)]

    def adjust(self, raw):
        transfer = movement(raw)
        ticket = transfer['ticket']
        prior = self.db.execute('SELECT * FROM stock_moves WHERE ticket=?', (ticket,)).fetchone()
        if prior:
            if dict(prior) != transfer:
                raise Rejected('conflict', 'stock movement was already booked with other details')
        else:
            inventory = self.stock(transfer['base'])
            if inventory['free'] + transfer['delta'] < 0:
                raise Rejected('stock', 'cannot remove bases committed to a classroom')
            self.db.execute('INSERT INTO stock_moves VALUES (:ticket,:base,:delta,:clerk)', transfer)
        return {'movement': transfer, 'remaining': self.stock(transfer['base'])}

    def movement_log(self, name):
        self.base(name)
        rows = self.db.execute('SELECT ticket,delta,clerk FROM stock_moves WHERE base=? ORDER BY ticket', (name,))
        return {'base': name, 'rows': [dict(item) for item in rows], 'stock': self.stock(name)}

    def list_bases(self, windows, include_held):
        if type(include_held) is not bool:
            raise Rejected('fields', 'include_held is a boolean')
        return {'windows': windows, 'bases': related_parts(windows, self.materials()['bases'], include_held)}

    def commitments(self, model):
        self.base(model)
        rows = self.db.execute('SELECT plan,spare,state FROM commitments WHERE base=? ORDER BY plan', (model,))
        return {'base': model, 'commitments': [dict(row) for row in rows]}

    def release(self, plan):
        current = self.commitment(plan)
        if current['state'] != 'held':
            raise Rejected('stock', 'used packing materials cannot return as unused')
        self.db.execute('DELETE FROM commitments WHERE plan=?', (plan,))
        return {'base': self.stock(current['base']), 'spare': self.spare_status(current['spare']) if current['spare'] else None}

    def spare_trail(self, spare):
        recorded = self.spare_status(spare)
        plan = self.db.execute('SELECT plan,base,state FROM commitments WHERE spare=?', (spare,)).fetchone()
        return {'spare': recorded, 'assigned': dict(plan) if plan else None}

    def net_used(self, windows):
        group = self.list_bases(windows, True)['bases']
        return {'windows': windows, 'initial_and_received': sum(row['quantity'] for row in group),
                'free': sum(row['free'] for row in group), 'held': sum(row['allocated'] for row in group),
                'used': sum(row['used'] for row in group)}

    def shortage(self, model, amount):
        needed = bounded(amount, 1, 5000)
        record = self.stock(model)
        return {'base': model, 'requested': needed, 'unreserved': record['free'], 'short_by': max(0, needed - record['free'])}
