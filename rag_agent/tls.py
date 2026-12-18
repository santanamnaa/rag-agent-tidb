import os
import ssl


def verified_tls():
    ca = os.getenv("TIDB_SSL_CA") or ssl.get_default_verify_paths().cafile
    if not ca:
        raise ValueError("Set TIDB_SSL_CA to a trusted CA bundle")
    return dict(ssl_ca=ca, ssl_verify_cert=True, ssl_verify_identity=True,
                ssl_disabled=False, connection_timeout=8)
