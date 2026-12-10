from ..coupons import Rack
from ..register import Rejected, bounded, entries, found, identifier
from .forms import checkpoint, color_labels, cover_by_pane, envelope, inspect_match, rejects, signed, stations, uniform_receipt


SCHEMA = ('''CREATE TABLE IF NOT EXISTS tests(run TEXT,scan TEXT,operator TEXT,minute INTEGER,result TEXT,
    PRIMARY KEY(run,scan),FOREIGN KEY(run,scan) REFERENCES scans(run,scan))''',)


class LightDesk:
    def __init__(self, db):
        self.db = db
        self.rack = Rack(db)

    def record(self, raw):
        clean = signed(raw)
        self.rack.belongs(clean['run'], clean['scan'])
        self.db.execute('INSERT OR IGNORE INTO tests VALUES (:run,:scan,:operator,:minute,:result)', clean)
        actual = self.result(clean['run'], clean['scan'])
        if any(actual[field] != value for field, value in clean.items()):
            raise Rejected('conflict', 'inspection scan cannot overwrite the first certified result')
        return actual

    def upload(self, raw):
        return [self.record(row) for row in envelope(raw)]

    def result(self, run, scan):
        return dict(found(self.db.execute('''SELECT t.*,p.pane FROM tests AS t JOIN scans AS p
                 ON p.run=t.run AND p.scan=t.scan WHERE t.run=? AND t.scan=?''', (identifier(run), identifier(scan))),
                          'scan has no final inspection result'))

    def roster(self, run):
        self.rack.run(run)
        rows = self.db.execute('''SELECT t.*,s.pane FROM tests t JOIN scans s ON t.run=s.run AND t.scan=s.scan
                                  WHERE t.run=? ORDER BY t.minute,t.scan''', (run,))
        return [dict(row) for row in rows]

    def passing(self, run, selected):
        scans = [identifier(scan) for scan in entries(selected, 1, 3)]
        if len(set(scans)) != len(scans):
            raise Rejected('duplicate', 'choose each inspection scan only once')
        result = [self.result(run, scan) for scan in scans]
        if any(item['result'] != 'clear' for item in result):
            raise Rejected('returned', 'a failed pane cannot be added to a classroom box')
        return color_labels(self.rack.panes(run), result)

    def audit(self, run):
        items = self.roster(run)
        return {'run': run, **checkpoint(items), 'physical_outcomes': cover_by_pane(items)}

    def activity(self, run, first, last):
        first = bounded(first, 0, 1000000)
        last = bounded(last, first, 1000000)
        source = self.roster(run)
        return {'run': run, 'first': first, 'last': last,
                'results': [item for item in source if first <= item['minute'] <= last]}

    def clear_register(self, run):
        roster = self.rack.panes(run)
        clear = [item for item in self.roster(run) if item['result'] == 'clear']
        return {'run': run, 'passing_scans': color_labels(roster, clear)}

    def outstanding(self, run):
        seen = {row['pane'] for row in self.roster(run)}
        roster = self.rack.panes(run)
        return {'run': run, 'untested': [pane['pane'] for pane in roster if pane['pane'] not in seen]}

    def physical(self, run, pane, cutoff):
        pane = identifier(pane)
        cutoff = bounded(cutoff, 0, 1000000)
        if all(row['pane'] != pane for row in self.rack.panes(run)):
            raise Rejected('missing', 'physical pane is absent from the rack')
        return {'run': run, **inspect_match(self.roster(run), pane, cutoff)}

    def station_load(self, run):
        return {'run': run, 'stations': stations(self.roster(run))}

    def printed(self, run, scan):
        result = self.result(run, scan)
        status = self.physical(run, result['pane'], result['minute'])
        return uniform_receipt(result, status['status'])

    def candidates(self, run, cutoff):
        upper = bounded(cutoff, 0, 1000000)
        history = self.roster(run)
        distinct = self.rack.panes(run)
        ready = []
        for item in distinct:
            evidence = inspect_match(history, item['pane'], upper)
            if evidence['status'] == 'clear':
                ready.append({**evidence, 'color': item['color']})
        return {'run': run, 'as_of': upper, 'clear_panes': ready}

    def reconcile(self, run, first, last):
        part = self.activity(run, first, last)
        return {'run': run, 'window': [first, last], 'physical_outcomes': cover_by_pane(part['results']),
                **checkpoint(part['results'])}

    def return_queue(self, run, cutoff):
        cutoff = bounded(cutoff, 0, 1000000)
        witnesses = self.activity(run, 0, cutoff)
        return {'run': run, 'cutoff': cutoff, 'returns_for_the_rack': rejects(witnesses['results'])}

    def booth_progress(self, run, operator):
        worker = identifier(operator)
        items = [item for item in self.roster(run) if item['operator'] == worker]
        return {'run': run, 'operator': worker, **checkpoint(items)}
