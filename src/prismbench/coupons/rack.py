import json

from ..register import Rejected, encoded, found, identifier
from .forms import compare_racks, intake, inventory_rows, roster_window, run_card, shard_breakdown


SCHEMA = (
    'CREATE TABLE IF NOT EXISTS runs(run TEXT PRIMARY KEY,title TEXT NOT NULL,expected INTEGER NOT NULL)',
    '''CREATE TABLE IF NOT EXISTS panes(run TEXT REFERENCES runs(run),pane TEXT,color TEXT,n INTEGER,d INTEGER,
       PRIMARY KEY(run,pane))''',
    '''CREATE TABLE IF NOT EXISTS scans(run TEXT,scan TEXT,pane TEXT,PRIMARY KEY(run,scan),
       FOREIGN KEY(run,pane) REFERENCES panes(run,pane))''',
    '''CREATE TABLE IF NOT EXISTS shards(run TEXT REFERENCES runs(run),shard TEXT NOT NULL,body TEXT NOT NULL,
       slots INTEGER NOT NULL,used INTEGER NOT NULL,PRIMARY KEY(run,shard))''',
)


class Rack:
    def __init__(self, db):
        self.db = db

    def open(self, raw):
        row = run_card(raw)
        self.db.execute('INSERT OR IGNORE INTO runs VALUES (:run,:title,:expected)', row)
        if self.run(row['run']) != row:
            raise Rejected('conflict', 'run registration does not match its previous card')
        return row

    def run(self, name):
        return dict(found(self.db.execute('SELECT * FROM runs WHERE run=?', (identifier(name),)), 'run has no rack card'))

    def append(self, raw):
        body = intake(raw)
        run, shard = body['run'], body['shard']
        settings = self.run(run)
        previous = self.db.execute('SELECT body FROM shards WHERE run=? AND shard=?', (run, shard)).fetchone()
        if previous:
            if json.loads(previous['body']) != body:
                raise Rejected('conflict', 'shard was previously received with different contents')
        else:
            for row in body['rows']:
                self._place(run, row)
            total = self.db.execute('SELECT COUNT(*) FROM panes WHERE run=?', (run,)).fetchone()[0]
            if total > settings['expected']:
                raise Rejected('count', 'more physical panes than the rack can accept')
            self.db.execute('INSERT INTO shards VALUES(?,?,?,?,?)', (run, shard, encoded(body), body['slots'], len(body['rows'])))
        return self.get_shard(run, shard)

    def _place(self, run, row):
        opportunity = row['opportunity']
        stored = (row['color'], opportunity['n'], opportunity['d'])
        pane = row['pane']
        self.db.execute('INSERT OR IGNORE INTO panes VALUES(?,?,?,?,?)', (run, pane, *stored))
        match = self.db.execute('SELECT color,n,d FROM panes WHERE run=? AND pane=?', (run, pane)).fetchone()
        if tuple(match) != stored:
            raise Rejected('conflict', 'physical pane has conflicting attributes or test odds')
        self.db.execute('INSERT OR IGNORE INTO scans VALUES(?,?,?)', (run, row['scan'], pane))
        observed = self.db.execute('SELECT pane FROM scans WHERE run=? AND scan=?', (run, row['scan'])).fetchone()
        if observed['pane'] != pane:
            raise Rejected('conflict', 'one scan cannot identify two physical panes')

    def get_shard(self, run, shard):
        row = found(self.db.execute('SELECT body FROM shards WHERE run=? AND shard=?', (identifier(run), identifier(shard))),
                    'shard has not arrived')
        return json.loads(row['body'])

    def panes(self, run):
        self.run(run)
        table = {}
        for item in self.db.execute('SELECT pane,color,n,d FROM panes WHERE run=? ORDER BY pane', (run,)):
            table[item['pane']] = {'pane': item['pane'], 'color': item['color'],
                                  'opportunity': {'n': item['n'], 'd': item['d']}, 'scans': []}
        for scan in self.db.execute('SELECT scan,pane FROM scans WHERE run=? ORDER BY scan', (run,)):
            table[scan['pane']]['scans'].append(scan['scan'])
        return list(table.values())

    def belongs(self, run, scan):
        row = found(self.db.execute('SELECT pane FROM scans WHERE run=? AND scan=?', (identifier(run), identifier(scan))),
                    'scan was not received on this rack')
        return row['pane']

    def layout(self, run):
        self.run(run)
        pages = [dict(item) for item in self.db.execute('SELECT shard,slots,used FROM shards WHERE run=? ORDER BY shard', (run,))]
        return {'run': run, **shard_breakdown(pages)}

    def colors(self, run):
        return {'run': run, 'colors': inventory_rows(self.panes(run))}

    def page(self, run, cursor, count):
        return {'run': run, **roster_window(self.panes(run), cursor, count)}

    def comparison(self, left, right):
        return {'runs': [left, right], **compare_racks(self.panes(left), self.panes(right))}

    def status(self, run):
        opened = self.run(run)
        present = self.db.execute('SELECT COUNT(*) FROM panes WHERE run=?', (run,)).fetchone()[0]
        return {**opened, 'present': present, 'awaiting': opened['expected'] - present}

    def aliases(self, run, pane):
        pane = identifier(pane)
        roster = self.panes(run)
        for recorded in roster:
            if recorded['pane'] == pane:
                return {'run': run, **recorded}
        raise Rejected('missing', 'pane is not present on this rack')
