#!/usr/bin/env python3
"""Run the showcase classroom assembly from fixtures/showcase-assembly.json.

The main counter database var/show.sqlite already holds the showcase and even
racks (loaded through the CLI).  This script walks the real desk entries:
supplies -> booking -> quote (both delivery options) -> schedule the chosen
wide plan under the valid showcase decision -> record inspection witnesses ->
pack the one box -> teacher pickup -> read panes/sources -> inventory.

It also attempts the even rack through the same scheduling entry to capture
the contrasting refusal.  The order open-day receives exactly one box: the
wide studio box with the demonstrator spare; the compact option is quoted
only and never scheduled.
"""
import json
import sys
from pathlib import Path

from prismbench.register import Rejected
from prismbench.workflow import BenchService

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'var' / 'show.sqlite'
ASSEMBLY = ROOT / 'fixtures' / 'showcase-assembly.json'
OUT = ROOT / 'work' / 'transcripts' / '14-main-lesson.json'

fixture = json.loads(ASSEMBLY.read_text(encoding='utf-8'))
desk = BenchService(str(DB))
trace = {}
checks = []


def check(label, actual, expected):
    ok = actual == expected
    checks.append({'check': label, 'ok': ok, 'actual': actual, 'expected': expected})
    if not ok:
        print(f'FAIL {label}: actual={actual!r} expected={expected!r}')


# --- materials on the counter -------------------------------------------------
for base in fixture['bases']:
    trace['file_base_' + base['base']] = desk.execute('base', [base])
trace['file_spare'] = desk.execute('spare', [fixture['spare']])

# --- the class order and the two candidate delivery plans ---------------------
trace['booking'] = desk.execute('booking', [fixture['booking']])
wide_spec = fixture['plans']['wide']
compact_spec = fixture['plans']['compact']
trace['quote_wide'] = desk.execute('quote', [wide_spec])
trace['quote_compact'] = desk.execute('quote', [compact_spec])

check('wide quote needs exactly two fresh rack panes',
      trace['quote_wide']['quoted']['needed_from_rack'], 2)
check('wide quote tail is the corrected showcase law',
      trace['quote_wide']['quoted']['modeled_tail'], {'n': 187, 'd': 256})
check('wide quote clears 7/10', trace['quote_wide']['quoted']['clears_floor'], True)
check('compact quote tail matches', trace['quote_compact']['quoted']['modeled_tail'],
      {'n': 187, 'd': 256})

# --- choose ONE delivery: the three-window permanent box + certified spare -----
trace['schedule_wide'] = desk.execute('schedule', [wide_spec])
check('showcase schedules without manual override',
      trace['schedule_wide']['review_note'], None)
check('wide recommendation is queue', trace['schedule_wide']['quoted']['recommendation'], 'queue')
trace['stock_studio_before_pack'] = desk.execute('stock', ['studio'])
trace['spare_before_pack'] = desk.execute('spare-status', ['demonstrator'])
check('studio base held by day-plan', trace['stock_studio_before_pack']['allocated'], 1)
check('studio not yet used', trace['stock_studio_before_pack']['used'], 0)
check('demonstrator spare held', trace['spare_before_pack']['status'], 'held')

# --- the contrasting even decision at the same real scheduling entry ----------
desk.execute('booking', [{'order': 'even-open-day', 'run': 'even',
                          'classroom': '对照桌', 'minimum_chance': {'n': 7, 'd': 10}}])
even_spec = {'plan': 'even-blocked-plan', 'order': 'even-open-day',
             'estimate': 'even-estimate', 'base': 'portable', 'spare': None}
trace['quote_even'] = desk.execute('quote', [even_spec])
check('even quote tail is 11/16', trace['quote_even']['quoted']['modeled_tail'],
      {'n': 11, 'd': 16})
check('even quote does not clear', trace['quote_even']['quoted']['clears_floor'], False)
try:
    desk.execute('schedule', [even_spec])
    trace['schedule_even'] = {'unexpected_success': True}
    checks.append({'check': 'even schedule refused', 'ok': False,
                   'actual': 'schedule succeeded', 'expected': 'Rejected yield'})
except Rejected as exc:
    trace['schedule_even_refused'] = {'reason': exc.reason, 'message': str(exc)}
    check('even schedule refusal reason', exc.reason, 'yield')
trace['stock_portable_after_even_attempt'] = desk.execute('stock', ['portable'])
check('blocked even attempt reserved nothing',
      trace['stock_portable_after_even_attempt']['allocated'], 0)

# --- inspector witnesses (the fixture's five reports) --------------------------
trace['inspections'] = desk.execute('inspect-many', [fixture['inspections']])
trace['candidates_at_14'] = desk.execute('candidates', ['showcase', 14])
check('only pane-a and pane-b are consistently clear by minute 14',
      sorted(row['pane'] for row in trace['candidates_at_14']['clear_panes']),
      ['pane-a', 'pane-b'])
trace['probe_pane_a'] = desk.execute('probe', ['showcase', 'pane-a', 14])
check('pane-a has two clear scan aliases', trace['probe_pane_a']['status'], 'clear')
check('pane-a witnesses', trace['probe_pane_a']['scans'], ['scan-a', 'scan-a-return'])

# --- pack the one box ----------------------------------------------------------
pack_request = fixture['pack']
trace['pack'] = desk.execute('pack', [pack_request])
window_map = [(w['slot'], w['kind'], w['pane'], w['color'], w['source'])
              for w in trace['pack']['windows']]
trace['window_map'] = window_map
check('box holds amber pane-a via scan-a in slot 1',
      window_map[0], (1, 'run', 'pane-a', 'amber', 'scan-a'))
check('box holds blue pane-b via scan-b in slot 2',
      window_map[1], (2, 'run', 'pane-b', 'blue', 'scan-b'))
check('box holds certified rose spare-rose via certificate-a in slot 3',
      window_map[2], (3, 'certified-spare', 'spare-rose', 'rose', 'certificate-a'))
check('exactly three windows', len(trace['pack']['windows']), 3)

trace['stock_studio_after_pack'] = desk.execute('stock', ['studio'])
trace['stock_portable_after_pack'] = desk.execute('stock', ['portable'])
trace['spare_after_pack'] = desk.execute('spare-status', ['demonstrator'])
check('studio base charged out once', trace['stock_studio_after_pack']['used'], 1)
check('studio no longer allocated', trace['stock_studio_after_pack']['allocated'], 0)
check('portable base untouched and free', trace['stock_portable_after_pack']['free'], 1)
check('demonstrator spare used', trace['spare_after_pack']['status'], 'used')
check('scan-a consumed by open-day-box',
      desk.execute('consumed-scan', ['showcase', 'scan-a'])['box'], 'open-day-box')
check('scan-b consumed by open-day-box',
      desk.execute('consumed-scan', ['showcase', 'scan-b'])['box'], 'open-day-box')

# --- teacher pickup and actual pane reading ------------------------------------
teacher = fixture['teacher']
receive_minute = fixture['receive_minute']
pickup_payload = {'box': pack_request['box'], 'teacher': teacher,
                  'minute': receive_minute, 'seal': trace['pack']['seal']}
trace['pickup'] = desk.execute('pickup', [pickup_payload])
check('receipt holder is lu', trace['pickup']['holder'], 'lu')
check('receipt seal matches pack', trace['pickup']['seal'], trace['pack']['seal'])

trace['receipt_readback'] = desk.execute('receipt', [pack_request['box']])
trace['series_1_3'] = desk.execute('series', [pack_request['box'], teacher, 1, 3])
trace['view_slot_1'] = desk.execute('view', [pack_request['box'], teacher, 1])
trace['view_slot_3'] = desk.execute('view', [pack_request['box'], teacher, 3])
trace['optical_path_slot_3'] = desk.execute('optical-path', [pack_request['box'], teacher, 3])
trace['class_card'] = desk.execute('class-card', [pack_request['box'], teacher])
trace['assembly_evidence'] = desk.execute('assembly-evidence', [pack_request['box']])
trace['contents'] = desk.execute('contents', [pack_request['box'], teacher])
trace['lesson_materials'] = desk.execute('lesson-materials', [pack_request['box'], teacher])
trace['packing_totals'] = desk.execute('packing-totals', ['showcase'])
trace['materials_ledger'] = desk.execute('materials', [])

check('series reads slots 1,2,3', [v['slot'] for v in trace['series_1_3']['views']], [1, 2, 3])
check('series slot 3 is the certified spare',
      trace['series_1_3']['views'][2]['window']['pane'], 'spare-rose')
check('view slot 1 source scan-a', trace['view_slot_1']['window']['source'], 'scan-a')
check('optical path slot 3 names spare glass',
      trace['optical_path_slot_3']['physical'], 'spare-rose')
check('printed card lists spare label',
      '3: rose (spare-rose)' in trace['class_card']['print_text'], True)
check('evidence groups certified-spare witness',
      trace['assembly_evidence']['sources']['certified-spare'][0],
      {'slot': 3, 'pane': 'spare-rose', 'witness': 'certificate-a'})
check('packing totals count one 3-window studio box',
      trace['packing_totals']['models'],
      [{'base': 'studio', 'boxes': 1, 'windows': 3, 'spares': 1}])

trace['checks'] = checks
OUT.write_text(json.dumps(trace, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
               encoding='utf-8')

failed = [c for c in checks if not c['ok']]
print(f"main lesson checks: {len(checks) - len(failed)}/{len(checks)} passed")
print('chosen delivery: wide day-plan -> studio 3-window box open-day-box '
      '(pane-a/scan-a, pane-b/scan-b, spare-rose/certificate-a)')
print('showcase decision:', trace['schedule_wide']['quoted'])
print('even decision   :', trace.get('schedule_even_refused'))
print('teacher series :', [(v['slot'], v['window']['pane'], v['window']['source'])
                           for v in trace['series_1_3']['views']])
print('stock studio   :', {k: trace['stock_studio_after_pack'][k]
                           for k in ('quantity', 'allocated', 'used', 'free')})
print('spare          :', trace['spare_after_pack']['status'])
print('transcript     :', OUT)
if failed:
    for item in failed:
        print('FAILED CHECK:', item)
    sys.exit(1)
