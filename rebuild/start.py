"""Start the hosted staff web with a public CA supplied by Railway."""
import os
import re
import ssl
import tempfile


def public_ca(pem):
    if not isinstance(pem, str) or len(pem) > 16384:
        raise ValueError('CA database belum tersedia.')
    if pem.count('-----BEGIN CERTIFICATE-----') != 1 or pem.count('-----END CERTIFICATE-----') != 1:
        raise ValueError('CA database belum tersedia.')
    try:
        ssl.PEM_cert_to_DER_cert(pem)
    except (ValueError, TypeError):
        raise ValueError('CA database belum tersedia.') from None
    fd, path = tempfile.mkstemp(prefix='lajur-ca-', suffix='.pem')
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as handle:
            handle.write(pem)
        return path
    except Exception:
        os.unlink(path)
        raise


def main():
    port = os.environ.get('PORT', '')
    if not re.fullmatch(r'[0-9]{1,5}', port) or not 1 <= int(port) <= 65535:
        raise SystemExit('Port layanan belum tersedia.')
    try:
        os.environ['LAJUR_DB_CA'] = public_ca(os.environ.get('LAJUR_DB_CA_PEM'))
    except (ValueError, OSError):
        raise SystemExit('CA database belum tersedia.') from None
    if os.environ.get('LAJUR_RECEIVING_ENABLED')=='1':
        from app.receiving_process import serve
        return serve(port)
    from app.recovery_boundary434 import server_target
    os.execvp('uvicorn', ('uvicorn', *server_target(), '--host', '0.0.0.0', '--port', port))


if __name__ == '__main__':
    main()
