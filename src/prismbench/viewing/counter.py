import json

from ..coupons import color
from ..packing import Assembly
from ..register import Rejected, bounded, encoded, found, identifier
from .scopes import delivery, hand_receipts, lamp_chart, manifest, materials, optical_path, shutters, signout_list, view_window, window_positions


SCHEMA = ('''CREATE TABLE IF NOT EXISTS pickups(box TEXT PRIMARY KEY REFERENCES boxes(id),teacher TEXT,minute INTEGER,
            body TEXT NOT NULL)''',)


class Classroom:
    def __init__(self, db):
        self.db = db
        self.bench = Assembly(db)

    def receive(self, raw):
        pickup = delivery(raw)
        box = self.bench.read(pickup['box'])
        if pickup['seal'] != box['seal']:
            raise Rejected('seal', 'pickup seal does not identify the packed window layout')
        if pickup['minute'] < box['request']['minute']:
            raise Rejected('minute', 'a box can only be received after assembly')
        result = manifest(box, pickup)
        self.db.execute('INSERT OR IGNORE INTO pickups VALUES(?,?,?,?)',
                        (result['box'], result['holder'], result['received_at'], encoded(result)))
        prior = self.receipt(result['box'])
        if prior != result:
            raise Rejected('picked-up', 'box is already in the hands of a classroom')
        return prior

    def receipt(self, box):
        row = found(self.db.execute('SELECT body FROM pickups WHERE box=?', (identifier(box),)), 'no classroom handoff exists')
        return json.loads(row['body'])

    def _read_holder(self, box, teacher):
        ready = self.receipt(box)
        if ready['holder'] != identifier(teacher):
            raise Rejected('holder', 'use the teacher on the window receipt')
        return ready

    def turn(self, box, teacher, slot):
        return view_window(self._read_holder(box, teacher), slot)

    def series(self, box, teacher, first, turns):
        return {'box': box, 'views': shutters(self._read_holder(box, teacher), turns, first)}

    def room_index(self, teacher, start, end):
        teacher = identifier(teacher)
        first = bounded(start, 0, 1000000)
        last = bounded(end, first, 1000000)
        rows = self.db.execute('SELECT body FROM pickups WHERE teacher=? AND minute BETWEEN ? AND ? ORDER BY minute,box',
                               (teacher, first, last))
        return [json.loads(row['body']) for row in rows]

    def contents(self, box, teacher):
        return materials(self._read_holder(box, teacher))

    def class_card(self, box, teacher):
        ticket = self._read_holder(box, teacher)
        which = self.bench.label(box)
        return {'order': ticket['order'], 'teacher': teacher, 'box': box, 'print_text': which['insert'],
                'window_count': len(ticket['windows']), 'seal': ticket['seal']}

    def roster_card(self, teacher, start, end):
        tickets = self.room_index(teacher, start, end)
        cards = hand_receipts(tickets)
        return {'teacher': teacher, 'boxes': cards, 'windows_total': sum(row['windows'] for row in cards)}

    def find_color(self, box, teacher, shade):
        return lamp_chart(self._read_holder(box, teacher), color(shade))

    def optical_path(self, box, teacher, slot):
        return {'box': box, **optical_path(self._read_holder(box, teacher), slot)}

    def signed_out(self, before):
        until = bounded(before, 0, 1000000)
        cursor = self.db.execute('SELECT body FROM pickups WHERE minute<=? ORDER BY minute,box', (until,))
        tickets = [json.loads(row['body']) for row in cursor]
        return {'before': until, 'picked_up': signout_list(tickets, until)}

    def custody(self, box):
        sealed = self.bench.read(box)
        timestamp = self.db.execute('SELECT teacher,minute FROM pickups WHERE box=?', (box,)).fetchone()
        return {'box': box, 'packer': sealed['request']['packer'], 'packed_at': sealed['request']['minute'],
                'picked_up_by': timestamp['teacher'] if timestamp else None,
                'picked_up_at': timestamp['minute'] if timestamp else None}

    def lesson_materials(self, box, teacher):
        receipt = self._read_holder(box, teacher)
        windows = window_positions(receipt, ('run', 'certified-spare'))
        return {'box': box, 'holder': teacher, 'fresh_views': windows['run'], 'reserve_views': windows['certified-spare']}

    def class_stats(self, teacher, start, end):
        items = self.room_index(teacher, start, end)
        parts = {'run': 0, 'certified-spare': 0}
        for receipt in items:
            for row in receipt['windows']:
                parts[row['kind']] += 1
        return {'teacher': teacher, 'boxes': len(items), 'views_by_kind': parts, 'from': start, 'to': end}

    def available_slots(self, box, teacher):
        receipt = self._read_holder(box, teacher)
        return {'box': box, 'holder': teacher, 'slots': [entry['slot'] for entry in receipt['windows']],
                'receipted_at': receipt['received_at']}
