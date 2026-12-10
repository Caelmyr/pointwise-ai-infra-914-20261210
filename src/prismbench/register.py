import json
import re
import sqlite3
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path


class Rejected(ValueError):
    def __init__(self, reason, detail):
        super().__init__(detail)
        self.reason = reason


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,47}', value):
        raise Rejected('id', 'use an identifier with lowercase letters, digits or hyphens')
    return value


def bounded(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Rejected('range', f'integer outside {low}..{high}')
    return value


def shape(obj, *keys):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Rejected('fields', 'expected ' + ', '.join(keys))
    return obj


def entries(items, least, most):
    if not isinstance(items, list) or not least <= len(items) <= most:
        raise Rejected('length', f'expected {least}..{most} entries')
    return items


def text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 96 or not value.isprintable():
        raise Rejected('text', 'expected a printed stockroom label')
    return value


def probability(value):
    shape(value, 'n', 'd')
    divisor = bounded(value['d'], 1, 10000)
    return Fraction(bounded(value['n'], 0, divisor), divisor)


def ratio(frac):
    return {'n': frac.numerator, 'd': frac.denominator}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def found(cursor, description):
    item = cursor.fetchone()
    if item is None:
        raise Rejected('missing', description)
    return item


class Logbook:
    def __init__(self, filename):
        self.filename = Path(filename)
        self.filename.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def access(self, write):
        con = sqlite3.connect(self.filename, isolation_level=None, timeout=4)
        con.row_factory = sqlite3.Row
        try:
            con.execute('PRAGMA foreign_keys = ON')
            con.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()
