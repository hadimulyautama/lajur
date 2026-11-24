"""Jalankan server hanya pada port yang diberikan Railway."""
import os
import re


def main():
    port = os.environ.get('PORT', '')
    if not re.fullmatch(r'[0-9]{1,5}', port) or not 1 <= int(port) <= 65535:
        raise SystemExit('Port layanan belum tersedia.')
    os.execvp('uvicorn', ('uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', port))


if __name__ == '__main__':
    main()
