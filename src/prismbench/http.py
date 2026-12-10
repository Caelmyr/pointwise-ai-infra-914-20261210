import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .register import Rejected, encoded
from .workflow import ROUTES


class Api(BaseHTTPRequestHandler):
    def send_json(self, status, content):
        data = encoded(content).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/healthz':
            self.send_json(200, {'name': 'prismbench', 'status': 'ready'})
        elif path == '/routes':
            self.send_json(200, sorted('/api/' + route for route in ROUTES))
        else:
            self.send_json(404, {'error': 'route'})

    def do_POST(self):
        path = urlsplit(self.path).path
        route = path.removeprefix('/api/')
        if not path.startswith('/api/') or route not in ROUTES:
            self.send_json(404, {'error': 'route'})
            return
        try:
            count = int(self.headers.get('Content-Length', 0))
            if not 0 < count <= 1_000_000:
                raise Rejected('body', 'provide a body up to one megabyte')
            content = json.loads(self.rfile.read(count))
            self.send_json(200, self.server.bench.execute(route, content))
        except Rejected as exc:
            status = 404 if exc.reason == 'missing' else 409 if exc.reason in {'packed', 'conflict', 'booked'} else 422
            self.send_json(status, {'error': exc.reason, 'message': str(exc)})
        except ValueError:
            self.send_json(400, {'error': 'json'})


def serve(bench, host, port):
    app = ThreadingHTTPServer((host, port), Api)
    app.bench = bench
    return app
