from inspect import signature

from . import coupons, inspection, orders, packing, reserve, viewing, yieldfit
from .register import Logbook, Rejected


DEPARTMENTS = (coupons, yieldfit, reserve, orders, inspection, packing, viewing)


def actions(service, writes, reads):
    return {**{route: (service, method, True) for route, method in writes.items()},
            **{route: (service, method, False) for route, method in reads.items()}}


ROUTES = {
    **actions(coupons.Rack, {'open': 'open', 'shard': 'append'}, {
        'rack': 'status', 'panes': 'panes', 'layout': 'layout', 'shard-detail': 'get_shard',
        'rack-colors': 'colors', 'rack-page': 'page', 'rack-comparison': 'comparison', 'aliases': 'aliases'}),
    **actions(yieldfit.Projections, {'estimate': 'estimate'}, {
        'projection': 'saved', 'reports': 'recent', 'chance': 'probability_on', 'interval': 'between',
        'acceptance': 'acceptance', 'percentile': 'percentile', 'tail-comparison': 'compare',
        'qualified': 'guaranteed', 'upside': 'upside', 'mean-history': 'means'}),
    **actions(reserve.Stores, {'base': 'file_base', 'spare': 'file_spare', 'adjust': 'adjust'}, {
        'stock': 'stock', 'spare-status': 'spare_status', 'materials': 'materials', 'moves': 'movement_log',
        'free-spares': 'available_spares', 'models': 'list_bases', 'holds': 'commitments',
        'spare-trail': 'spare_trail', 'stock-totals': 'net_used', 'base-shortage': 'shortage'}),
    **actions(orders.Schedule, {'booking': 'book', 'schedule': 'schedule', 'cancel': 'cancel'}, {
        'quote': 'quote', 'status': 'status', 'queue': 'queue', 'booking-card': 'order', 'work-card': 'work_card',
        'cancelled': 'cancelled', 'classes': 'class_roster', 'pending-material': 'pending_material'}),
    **actions(inspection.LightDesk, {'inspect': 'record', 'inspect-many': 'upload'}, {
        'inspection-log': 'audit', 'passes': 'clear_register', 'probe': 'physical', 'open-tests': 'outstanding',
        'station-load': 'station_load', 'test-slip': 'printed', 'candidates': 'candidates',
        'reconcile': 'reconcile', 'return-queue': 'return_queue', 'inspector-progress': 'booth_progress'}),
    **actions(packing.Assembly, {'pack': 'assemble'}, {
        'sealed': 'read', 'instruction': 'instruction', 'insert': 'label', 'for-plan': 'packed_for',
        'packed-ledger': 'ledger', 'window-check': 'check_slots', 'assembly-evidence': 'assembly_evidence',
        'packing-totals': 'totals', 'benches': 'benches', 'rotation': 'rotations', 'consumed-scan': 'consumed_scan'}),
    **actions(viewing.Classroom, {'pickup': 'receive'}, {
        'receipt': 'receipt', 'view': 'turn', 'series': 'series', 'class-index': 'room_index', 'contents': 'contents',
        'class-card': 'class_card', 'attendance': 'roster_card', 'find-color': 'find_color',
        'optical-path': 'optical_path', 'signed-out': 'signed_out', 'custody': 'custody',
        'lesson-materials': 'lesson_materials', 'class-stats': 'class_stats', 'available-slots': 'available_slots'}),
}


class BenchService:
    def __init__(self, filename):
        self.db = Logbook(filename)
        with self.db.access(True) as con:
            for department in DEPARTMENTS:
                for statement in department.SCHEMA:
                    con.execute(statement)

    def execute(self, action, inputs):
        if not isinstance(action, str) or action not in ROUTES:
            raise Rejected('action', 'unknown workshop operation')
        if not isinstance(inputs, list):
            raise Rejected('arguments', 'expected a JSON array of operation arguments')
        department, method, writing = ROUTES[action]
        with self.db.access(writing) as con:
            handler = getattr(department(con), method)
            try:
                signature(handler).bind(*inputs)
            except TypeError as exc:
                raise Rejected('arguments', str(exc)) from exc
            return handler(*inputs)
