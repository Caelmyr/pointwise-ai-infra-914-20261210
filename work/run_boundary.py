#!/usr/bin/env python3
"""Boundary re-test on a freshly reopened counter library var/boundary.sqlite.

Phase 1: only the two clear scans of the SAME physical pane (scan-a and
scan-a-return, both -> pane-a) are recorded; the operator tries to finish the
day-plan box that needs TWO distinct rack panes from them.  The pack must be
refused: no sealed box, and the held studio base / demonstrator spare must
not be charged out.

Phase 2: the counter is reopened (new BenchService on the same file), the
second physical witness scan-b is cleared, and the same plan packs, is picked
up by teacher lu and its panes/sources are actually read.

The final process-level reopen, receipt readback and duplicate pack resend are
driven through the CLI afterwards by the operator shell.
"""
import json
import sys
from pathlib import Path

from prismbench.rehearsal import receive
from prismbench.register import Rejected
from prismbench.workflow import BenchService

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'var' / 'boundary.sqlite'
SHOWCASE = ROOT / 'fixtures' / 'showcase.json'
ASSEMBLY = ROOT / 'fixtures' / 'showcase-assembly.json'
OUT = ROOT / 'work' / 'transcripts' / '28-boundary.json'

if DB.exists():
    DB.unlink()
for suffix in ('-wal', '-shm'):
    p = Path(str(DB) + suffix)
    if p.exists():
        p.unlink()

showcase_doc = json.loads(SHOWCASE.read_text(encoding='utf-8'))
assembly = json.loads(ASSEMBLY.read_text(encoding='utf-8'))
trace = {'phases': []}
checks = []


def check(label, ok, actual, expected=None):
    checks.append({'check': label, 'ok': bool(ok), 'actual': actual, 'expected': expected})
    print(('PASS' if ok else 'FAIL'), '-', label, '' if ok else f'actual={actual!r} expected={expected!r}')


desk = BenchService(str(DB))
receive(desk, showcase_doc)
for base in assembly['bases']:
    desk.execute('base', [base])
desk.execute('spare', [assembly['spare']])
desk.execute('booking', [assembly['booking']])
plan_spec = assembly['plans']['wide']
scheduled = desk.execute('schedule', [plan_spec])
check('same valid showcase decision schedules wide plan',
      scheduled['quoted']['modeled_tail'] == {'n': 187, 'd': 256}
      and scheduled['review_note'] is None, scheduled['quoted'])

# ---- Phase 1: two clear scans, one physical original -------------------------
same_pane_witnesses = [row for row in assembly['inspections']
                       if row['scan'] in ('scan-a', 'scan-a-return')]
trace['phase1_witnesses'] = same_pane_witnesses
desk.execute('inspect-many', [same_pane_witnesses])
probe_a = desk.execute('probe', ['showcase', 'pane-a', 16])
check('both aliases are clear for the same pane-a', probe_a['status'] == 'clear'
      and probe_a['scans'] == ['scan-a', 'scan-a-return'], probe_a)

bad_request = {'plan': 'day-plan', 'box': 'open-day-box',
               'scans': ['scan-a', 'scan-a-return'], 'minute': 16, 'packer': 'xu'}
trace['bad_pack_request'] = bad_request
try:
    desk.execute('pack', [bad_request])
    trace['bad_pack'] = {'unexpected_success': True}
    check('same-pane double scan pack is refused', False, 'pack succeeded')
except Rejected as exc:
    trace['bad_pack_refused'] = {'reason': exc.reason, 'message': str(exc)}
    check('same-pane double scan pack refused with duplicate-pane',
          exc.reason == 'duplicate-pane', exc.reason, 'duplicate-pane')

try:
    desk.execute('sealed', ['open-day-box'])
    check('no box is sealed after the failed attempt', False, 'sealed read succeeded')
except Rejected as exc:
    check('no box is sealed after the failed attempt', exc.reason == 'missing', exc.reason, 'missing')

instruction = desk.execute('instruction', ['day-plan'])
check('plan still has no packed box', instruction['already_packed'] is False, instruction)
stock_studio = desk.execute('stock', ['studio'])
stock_portable = desk.execute('stock', ['portable'])
spare = desk.execute('spare-status', ['demonstrator'])
totals = desk.execute('packing-totals', ['showcase'])
consumed_a = desk.execute('consumed-scan', ['showcase', 'scan-a'])
status = desk.execute('status', ['day-plan'])
trace['after_failed_attempt'] = {
    'stock_studio': stock_studio, 'stock_portable': stock_portable, 'spare': spare,
    'packing_totals': totals, 'consumed_scan_a': consumed_a, 'plan_state': status['state']}
check('studio base remains held (allocated=1, used=0)',
      stock_studio['allocated'] == 1 and stock_studio['used'] == 0 and stock_studio['free'] == 0,
      stock_studio)
check('demonstrator spare remains held, not used', spare['status'] == 'held', spare['status'])
check('portable base untouched', stock_portable['free'] == 1 and stock_portable['used'] == 0,
      stock_portable)
check('no packed boxes for showcase', totals['packed'] == 0, totals)
check('scan-a not consumed', consumed_a['box'] is None, consumed_a)
check('plan commitment still held', status['state']['state'] == 'held', status['state'])

# ---- Reopen the counter against the same file ---------------------------------
del desk
desk = BenchService(str(DB))
reopened_status = desk.execute('status', ['day-plan'])
check('after reopen the held reservation is still readable',
      reopened_status['state']['state'] == 'held', reopened_status['state'])

# ---- Phase 2: the distinct second physical witness ----------------------------
desk.execute('inspect', [{'run': 'showcase', 'scan': 'scan-b', 'operator': 'lin',
                          'minute': 12, 'result': 'clear'}])
candidates = desk.execute('candidates', ['showcase', 16])
check('now pane-a and pane-b are consistently clear',
      sorted(row['pane'] for row in candidates['clear_panes']) == ['pane-a', 'pane-b'],
      candidates['clear_panes'])

good_request = {'plan': 'day-plan', 'box': 'open-day-box',
                'scans': ['scan-a', 'scan-b'], 'minute': 16, 'packer': 'xu'}
packed = desk.execute('pack', [good_request])
trace['good_pack'] = packed
check('successful box has three windows in the fixed order',
      [(w['slot'], w['pane'], w['source'], w['kind']) for w in packed['windows']] == [
          (1, 'pane-a', 'scan-a', 'run'),
          (2, 'pane-b', 'scan-b', 'run'),
          (3, 'spare-rose', 'certificate-a', 'certified-spare')],
      packed['windows'])

stock_studio_after = desk.execute('stock', ['studio'])
spare_after = desk.execute('spare-status', ['demonstrator'])
check('studio charged exactly once by the successful pack',
      stock_studio_after['used'] == 1 and stock_studio_after['allocated'] == 0,
      stock_studio_after)
check('spare now used by the successful pack', spare_after['status'] == 'used', spare_after)

receipt = desk.execute('pickup', [{'box': 'open-day-box', 'teacher': 'lu',
                                   'minute': 18, 'seal': packed['seal']}])
trace['receipt'] = receipt
series = desk.execute('series', ['open-day-box', 'lu', 1, 3])
trace['series'] = series
check('teacher reads all three actual panes in rotation',
      [(v['slot'], v['window']['pane'], v['window']['source']) for v in series['views']] == [
          (1, 'pane-a', 'scan-a'), (2, 'pane-b', 'scan-b'),
          (3, 'spare-rose', 'certificate-a')],
      series['views'])
trace['checks'] = checks
OUT.write_text(json.dumps(trace, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
               encoding='utf-8')

failed = [c for c in checks if not c['ok']]
print(f'\nboundary checks: {len(checks) - len(failed)}/{len(checks)} passed')
print('transcript:', OUT)
if failed:
    sys.exit(1)
