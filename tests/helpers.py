"""Local TLS servers for tests: a real OpenSSL TLS 1.3 server and a fake post-quantum server."""
from __future__ import annotations

import datetime as dt
import os
import socket
import ssl
import struct
import tempfile
import threading

from qvc.tls_probe import HRR_RANDOM


def make_cert() -> tuple[str, str]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(1)
            .not_valid_before(now).not_valid_after(now + dt.timedelta(days=30))
            .sign(key, hashes.SHA256()))
    d = tempfile.mkdtemp()
    cp, kp = os.path.join(d, "c.pem"), os.path.join(d, "k.pem")
    open(cp, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    open(kp, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()))
    return cp, kp


def real_tls_server(classical_only: bool = False) -> tuple[int, threading.Event]:
    """Real OpenSSL server. OpenSSL 3.5+ offers X25519MLKEM768 by default; classical_only restricts to P-256."""
    cp, kp = make_cert()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cp, kp)
    if classical_only:
        ctx.set_ecdh_curve("prime256v1")
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(16)
    port = srv.getsockname()[1]
    stop = threading.Event()

    def loop():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                c, _ = srv.accept()
            except OSError:
                continue
            threading.Thread(target=_serve_tls, args=(ctx, c), daemon=True).start()
        srv.close()

    threading.Thread(target=loop, daemon=True).start()
    return port, stop


def _serve_tls(ctx, c):
    try:
        with ctx.wrap_socket(c, server_side=True) as s:
            s.recv(1)
    except Exception:  # noqa: BLE001
        pass


def fake_pq_server(supported: set[int]) -> tuple[int, threading.Event]:
    """Answers a ClientHello with HelloRetryRequest if it offers a supported group, else an alert."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(16)
    port = srv.getsockname()[1]
    stop = threading.Event()

    def handle(c):
        try:
            hdr = c.recv(5)
            ln = struct.unpack("!H", hdr[3:5])[0]
            data = b""
            while len(data) < ln:
                data += c.recv(ln - len(data))
            groups = _offered_groups(data)
            chosen = next((g for g in groups if g in supported), None)
            if chosen is None:
                c.sendall(b"\x15\x03\x03\x00\x02\x02\x28")
            else:
                exts = struct.pack("!HHH", 0x002B, 2, 0x0304) + struct.pack("!HHH", 0x0033, 2, chosen)
                body = b"\x03\x03" + HRR_RANDOM + b"\x00" + b"\x13\x01" + b"\x00" + struct.pack("!H", len(exts)) + exts
                hs = b"\x02" + len(body).to_bytes(3, "big") + body
                c.sendall(b"\x16\x03\x03" + struct.pack("!H", len(hs)) + hs)
        finally:
            c.close()

    def loop():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                c, _ = srv.accept()
            except OSError:
                continue
            threading.Thread(target=handle, args=(c,), daemon=True).start()
        srv.close()

    threading.Thread(target=loop, daemon=True).start()
    return port, stop


def _offered_groups(hs: bytes) -> list[int]:
    body = hs[4:]
    p = 2 + 32
    p += 1 + body[p]
    cs = struct.unpack("!H", body[p:p + 2])[0]
    p += 2 + cs
    p += 1 + body[p]
    end = p + 2 + struct.unpack("!H", body[p:p + 2])[0]
    p += 2
    while p < end:
        t, ln = struct.unpack("!HH", body[p:p + 4])
        if t == 0x000A:
            n = struct.unpack("!H", body[p + 4:p + 6])[0]
            return [struct.unpack("!H", body[p + 6 + i:p + 8 + i])[0] for i in range(0, n, 2)]
        p += 4 + ln
    return []
