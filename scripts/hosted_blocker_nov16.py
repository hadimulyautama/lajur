"""Deliberately prevent hosted startup until a real hosted adapter is accepted.

This file intentionally does not import Django, read settings or inspect env.
There is no override switch. It is not a readiness endpoint.
"""
import sys


def main() -> int:
    print('Lajur hosted startup is disabled: hosted database, security, storage and recovery gates remain open.', file=sys.stderr)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
