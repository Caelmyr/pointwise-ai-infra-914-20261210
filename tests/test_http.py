import json
import threading
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from prismbench.http import serve
from workbench_case import BenchCase


class TestTransport(BenchCase):
    def setUp(self):
        super().setUp()
        self.http = serve(self.desk, '127.0.0.1', 0)
        self.origin = f'http://127.0.0.1:{self.http.server_port}'
        self.thread = threading.Thread(target=self.http.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.shutdown)
        self.opener = build_opener(ProxyHandler({}))

    def shutdown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(2)

    def lookup(self, path, details=None):
        raw = None if details is None else json.dumps(details).encode('utf-8')
        with self.opener.open(Request(self.origin + path, raw), timeout=2) as reply:
            return json.load(reply)

    def test_projection_and_served_views_have_shared_durable_state(self):
        self.assertEqual(self.lookup('/healthz')['status'], 'ready')
        self.assertIn('/api/view', self.lookup('/routes'))
        self.configure(wide=True)
        self.clear_two()
        seal = self.lookup('/api/pack', [self.packed()])
        issued = self.lookup('/api/pickup', [self.picked(seal)])
        self.assertEqual(self.call('receipt', 'box-a'), issued)
        self.assertEqual(self.lookup('/api/view', ['box-a', 'lu', 3])['window']['pane'], 'spare-rose')

    def test_refused_routes_and_arguments_cannot_change_stock(self):
        self.supplies()
        with self.assertRaises(HTTPError) as refused:
            self.lookup('/api/adjust', ['not-a-movement'])
        with refused.exception as response:
            self.assertEqual(response.code, 422)
            self.assertEqual(json.load(response)['error'], 'fields')
        self.assertEqual(self.lookup('/api/stock', ['portable'])['free'], 1)
