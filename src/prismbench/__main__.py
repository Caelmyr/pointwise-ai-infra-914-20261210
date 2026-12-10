import argparse
import json
import sys
from pathlib import Path

from .http import serve
from .register import Rejected, bounded, encoded
from .rehearsal import benchmark, demo, receive, verify_nominal
from .workflow import BenchService, ROUTES


def arguments():
    cli = argparse.ArgumentParser(description='Forecast, pack and open classroom kaleidoscope windows')
    cli.add_argument('--db', default='var/kits.sqlite')
    sub = cli.add_subparsers(dest='mode', required=True)
    routine = sub.add_parser('demo', help='pack and hand off the routine box')
    routine.add_argument('--fixture', default='fixtures/routine.json')
    records = sub.add_parser('load', help='receive rack shards and file a projection')
    records.add_argument('file')
    call = sub.add_parser('desk', help='call a workshop action with a JSON argument array')
    call.add_argument('action', choices=sorted(ROUTES))
    call.add_argument('arguments', nargs='?', default='[]')
    timed = sub.add_parser('bench', help='measure the existing forecast engine')
    timed.add_argument('--rounds', type=int, default=80)
    timed.add_argument('--panes', type=int, default=33)
    fault = sub.add_parser('fault-replay', help='check repeated rack order and degenerate known probabilities')
    fault.add_argument('--seed', type=int, default=103)
    fault.add_argument('--cases', type=int, default=128)
    listener = sub.add_parser('serve')
    listener.add_argument('--host', default='127.0.0.1')
    listener.add_argument('--port', type=int, default=19320)
    return cli.parse_args()


def read(name):
    path = Path(name)
    if path.stat().st_size > 4_000_000:
        raise Rejected('size', 'manifest is over the 4 MB document limit')
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    params = arguments()
    try:
        if params.mode == 'bench':
            outcome = benchmark(bounded(params.rounds, 1, 10000), bounded(params.panes, 1, 128))
        elif params.mode == 'fault-replay':
            outcome = verify_nominal(params.seed, bounded(params.cases, 1, 10000))
        else:
            service = BenchService(params.db)
            if params.mode == 'serve':
                with serve(service, params.host, params.port) as server:
                    try:
                        server.serve_forever()
                    except KeyboardInterrupt:
                        pass
                return 0
            if params.mode == 'demo':
                outcome = demo(service, read(params.fixture))
            elif params.mode == 'load':
                outcome = receive(service, read(params.file))
            else:
                value = params.arguments
                payload = read(value[1:]) if value.startswith('@') else json.loads(value)
                outcome = service.execute(params.action, payload)
        print(encoded(outcome))
        return 0
    except (ValueError, OSError) as exc:
        print(encoded({'error': getattr(exc, 'reason', 'input'), 'message': str(exc)}), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
