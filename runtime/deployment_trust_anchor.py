"""Release-owned trust anchors. Empty pins deliberately deny startup.

The authorized build owner must install independently verified public key,
OpenSSL executable and migration digests here before hashing the release.
No value is loaded from request, environment, or signed document itself.
"""
CONFIG_KEY_SHA256=None
RECOVERY_KEY_SHA256=None
OPENSSL_SHA256=None
MIGRATION_SHA256=None
