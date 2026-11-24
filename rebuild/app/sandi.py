"""Password hash for new synthetic accounts; never log a password."""
import hashlib
import hmac
import re
import secrets

ITERATIONS = 310_000


def buat(value: str) -> str:
    if type(value) is not str or not 12 <= len(value) <= 256:
        raise ValueError('Sandi tidak valid.')
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', value.encode('utf-8'), bytes.fromhex(salt), ITERATIONS).hex()
    return f'pbkdf2_sha256${ITERATIONS}${salt}${digest}'


def cocok(value: str, encoded: str) -> bool:
    try:
        kind, iterations, salt, expected = encoded.split('$')
        if (kind != 'pbkdf2_sha256' or not iterations.isascii() or not iterations.isdigit()
            or not 310_000 <= int(iterations) <= 1_000_000 or not re.fullmatch(r'[0-9a-f]{32}', salt)
            or not re.fullmatch(r'[0-9a-f]{64}', expected) or type(value) is not str or len(value) > 256):
            return False
        actual = hashlib.pbkdf2_hmac('sha256', value.encode('utf-8'), bytes.fromhex(salt), int(iterations)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, AttributeError, UnicodeError):
        return False
