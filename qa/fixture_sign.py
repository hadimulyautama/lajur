"""Synthetic build-fixture signer. Run as a separate preparation process only.

It accepts a bounded synthetic document on stdin. A fresh throwaway private key
is generated in a temporary directory and removed before public outputs are
printed. It neither accepts nor creates hosted deployment authority.
"""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    payload = sys.stdin.buffer.read(32769)
    if not payload or len(payload) > 32768:
        raise SystemExit('fixture payload unavailable')
    with tempfile.TemporaryDirectory(prefix='lajur-signing-fixture-') as root:
        root = Path(root)
        private, public, data, signature = (root / name for name in ('key.pem', 'public.pem', 'document', 'signature'))
        data.write_bytes(payload)
        quiet = dict(check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        subprocess.run(['/usr/bin/openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', str(private)], **quiet)
        subprocess.run(['/usr/bin/openssl', 'pkey', '-in', str(private), '-pubout', '-out', str(public)], **quiet)
        subprocess.run(['/usr/bin/openssl', 'dgst', '-sha256', '-sign', str(private), '-out', str(signature), str(data)], **quiet)
        public_bytes, signature_bytes = public.read_bytes(), signature.read_bytes()
    print(json.dumps({'public_b64':base64.b64encode(public_bytes).decode('ascii'),
                      'signature_b64':base64.b64encode(signature_bytes).decode('ascii')}))


if __name__ == '__main__':
    main()
