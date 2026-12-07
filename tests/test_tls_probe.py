import ssl

import pytest

from qvc.tls_probe import probe_group, fetch_certificate
from tests.helpers import real_tls_server, fake_pq_server

OPENSSL_PQ = ssl.OPENSSL_VERSION_INFO >= (3, 5)


@pytest.mark.skipif(not OPENSSL_PQ, reason="needs OpenSSL 3.5+ for a real post-quantum server")
def test_real_openssl_server_with_ml_kem_is_detected():
    port, stop = real_tls_server()
    try:
        assert probe_group("127.0.0.1", port, 0x11EC)["supported"] is True
    finally:
        stop.set()


def test_real_classical_server_refuses_pq():
    port, stop = real_tls_server(classical_only=True)
    try:
        assert probe_group("127.0.0.1", port, 0x0017)["supported"] is True  # control group
        r = probe_group("127.0.0.1", port, 0x11EC)
        assert r["supported"] is False, r
        cert = fetch_certificate("127.0.0.1", port)
        assert cert.tls_version == "TLSv1.3"
        assert cert.key_type.startswith("EC") and not cert.post_quantum
    finally:
        stop.set()


def test_fake_pq_server_detected():
    port, stop = fake_pq_server({0x11EC})
    try:
        assert probe_group("127.0.0.1", port, 0x11EC)["supported"] is True
        assert probe_group("127.0.0.1", port, 0x6399)["supported"] is False
    finally:
        stop.set()


def test_unreachable_is_unknown():
    r = probe_group("127.0.0.1", 1, 0x11EC, timeout=1)
    assert r["supported"] is None
