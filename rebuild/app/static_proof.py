"""Keep a successful comparison of files and constants shipped in this image.

They cannot change while the process runs. A failed proof is never kept, and
nothing read from a database belongs here.
"""
from functools import wraps


def once(proof):
    proven = []

    @wraps(proof)
    def check():
        if not proven and proof() is True:
            proven.append(True)
        return bool(proven)
    check.forget = proven.clear
    return check
