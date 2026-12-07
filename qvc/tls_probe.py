"""Post-quantum TLS probes using hand-built TLS 1.3 ClientHello messages.

The probe offers ONE key-exchange group in supported_groups and sends an EMPTY key_share.
A TLS 1.3 server that supports the group must answer with a HelloRetryRequest naming it;
a server that does not support it answers with an alert (or falls back to TLS 1.2).
No post-quantum maths is needed on our side, and nothing beyond the hello is exchanged.
"""
from __future__ import annotations

import os
import socket
import ssl
import struct
from dataclasses import dataclass, field, asdict
from typing import Callable

GROUPS = {
    0x11EC: "X25519MLKEM768",
    0x11EB: "SecP256r1MLKEM768",
    0x11ED: "SecP384r1MLKEM1024",
    0x6399: "X25519Kyber768Draft00",
    0x001D: "x25519",
    0x0017: "secp256r1",
}
PQ_GROUPS = [0x11EC, 0x11EB, 0x11ED, 0x6399]
HRR_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")

ML_DSA_OIDS = {
    "2.16.840.1.101.3.4.3.17": "ML-DSA-44",
    "2.16.840.1.101.3.4.3.18": "ML-DSA-65",
    "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
}


def _ext(ext_type: int, body: bytes) -> bytes:
    return struct.pack("!HH", ext_type, len(body)) + body


def build_client_hello(host: str, group: int) -> bytes:
    sni = host.encode("idna")
    exts = b""
    if sni and not _is_ip(host):
        name = b"\x00" + struct.pack("!H", len(sni)) + sni
        exts += _ext(0x0000, struct.pack("!H", len(name)) + name)
    exts += _ext(0x000A, struct.pack("!HH", 2, group))  # supported_groups: one group
    sigs = [0x0403, 0x0503, 0x0603, 0x0804, 0x0805, 0x0806, 0x0401, 0x0501, 0x0601, 0x0807, 0x0904, 0x0905, 0x0906]
    sig_body = b"".join(struct.pack("!H", s) for s in sigs)
    exts += _ext(0x000D, struct.pack("!H", len(sig_body)) + sig_body)
    exts += _ext(0x002B, b"\x02\x03\x04")  # supported_versions: TLS 1.3 only
    exts += _ext(0x002D, b"\x01\x01")  # psk_key_exchange_modes: psk_dhe_ke
    exts += _ext(0x0033, b"\x00\x00")  # key_share: no shares -> forces HelloRetryRequest
    suites = b"\x13\x01\x13\x02\x13\x03"
    body = (b"\x03\x03" + os.urandom(32) + b"\x20" + os.urandom(32)
            + struct.pack("!H", len(suites)) + suites + b"\x01\x00"
            + struct.pack("!H", len(exts)) + exts)
    hs = b"\x01" + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x01" + struct.pack("!H", len(hs)) + hs


def _is_ip(host: str) -> bool:
    try:
        socket.inet_pton(socket.AF_INET6 if ":" in host else socket.AF_INET, host)
        return True
    except OSError:
        return False


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("connection closed")
        data += chunk
    return data


def parse_server_response(sock: socket.socket) -> dict:
    """Read the first TLS record and classify it."""
    header = _recv_exact(sock, 5)
    ctype, _ver, length = header[0], header[1:3], struct.unpack("!H", header[3:5])[0]
    payload = _recv_exact(sock, length)
    if ctype == 0x15:
        level, desc = payload[0], payload[1] if len(payload) > 1 else -1
        return {"kind": "alert", "alert": desc}
    if ctype != 0x16 or payload[0] != 0x02:
        return {"kind": "unexpected", "content_type": ctype}
    body = payload[4:]
    random = body[2:34]
    sid_len = body[34]
    p = 35 + sid_len + 3  # cipher suite (2) + compression (1)
    ext_total = struct.unpack("!H", body[p:p + 2])[0] if len(body) > p + 1 else 0
    p += 2
    end = p + ext_total
    selected_group, version = None, 0x0303
    while p + 4 <= end:
        etype, elen = struct.unpack("!HH", body[p:p + 4])
        edata = body[p + 4:p + 4 + elen]
        if etype == 0x002B and elen >= 2:
            version = struct.unpack("!H", edata[:2])[0]
        if etype == 0x0033 and elen >= 2:
            selected_group = struct.unpack("!H", edata[:2])[0]
        p += 4 + elen
    return {
        "kind": "hrr" if random == HRR_RANDOM else "server_hello",
        "tls13": version == 0x0304,
        "selected_group": selected_group,
    }


def probe_group(host: str, port: int, group: int, timeout: float = 6.0,
                prelude: Callable[[socket.socket], None] | None = None) -> dict:
    """Return {'group', 'name', 'supported': True/False/None, 'detail'}."""
    out = {"group": group, "name": GROUPS.get(group, hex(group)), "supported": None, "detail": ""}
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            if prelude:
                prelude(sock)
            sock.sendall(build_client_hello(host, group))
            resp = parse_server_response(sock)
    except (OSError, ConnectionError, ValueError, IndexError) as exc:
        out["detail"] = f"no answer: {exc.__class__.__name__}: {exc}"
        return out
    if resp["kind"] == "hrr" and resp.get("selected_group") == group:
        out["supported"], out["detail"] = True, "server asked for this group (HelloRetryRequest)"
    elif resp["kind"] == "alert":
        out["supported"], out["detail"] = False, f"server refused (TLS alert {resp['alert']})"
    elif resp["kind"] == "server_hello" and not resp.get("tls13"):
        out["supported"], out["detail"] = False, "server fell back to TLS 1.2"
    else:
        out["supported"], out["detail"] = False, f"unexpected response: {resp}"
    return out


@dataclass
class CertInfo:
    subject: str = ""
    issuer: str = ""
    signature_algorithm: str = ""
    key_type: str = ""
    key_size: int | None = None
    not_after: str = ""
    post_quantum: bool = False
    tls_version: str = ""
    cipher: str = ""
    error: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def fetch_certificate(host: str, port: int = 443, timeout: float = 6.0,
                      prelude: Callable[[socket.socket], None] | None = None) -> CertInfo:
    info = CertInfo()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        raw = socket.create_connection((host, port), timeout=timeout)
        raw.settimeout(timeout)
        if prelude:
            prelude(raw)
        with ctx.wrap_socket(raw, server_hostname=None if _is_ip(host) else host) as tls:
            der = tls.getpeercert(binary_form=True)
            info.tls_version = tls.version() or ""
            info.cipher = (tls.cipher() or ("",))[0]
    except (OSError, ssl.SSLError) as exc:
        info.error = f"{exc.__class__.__name__}: {exc}"
        return info
    _describe_cert(der, info)
    return info


def _describe_cert(der: bytes, info: CertInfo) -> None:
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.asymmetric import rsa, ec, ed25519
    except ImportError:
        info.error = "install 'cryptography' for certificate details"
        return
    try:
        cert = x509.load_der_x509_certificate(der)
    except Exception as exc:  # noqa: BLE001
        info.error = f"certificate parse failed: {exc}"
        return
    oid = cert.signature_algorithm_oid.dotted_string
    info.signature_algorithm = ML_DSA_OIDS.get(oid) or getattr(cert.signature_algorithm_oid, "_name", oid)
    info.post_quantum = oid in ML_DSA_OIDS
    info.subject = cert.subject.rfc4514_string()
    info.issuer = cert.issuer.rfc4514_string()
    try:
        info.not_after = cert.not_valid_after_utc.date().isoformat()
    except AttributeError:
        info.not_after = cert.not_valid_after.date().isoformat()
    try:
        key = cert.public_key()
        if isinstance(key, rsa.RSAPublicKey):
            info.key_type, info.key_size = "RSA", key.key_size
        elif isinstance(key, ec.EllipticCurvePublicKey):
            info.key_type, info.key_size = f"EC {key.curve.name}", key.key_size
        elif isinstance(key, ed25519.Ed25519PublicKey):
            info.key_type = "Ed25519"
        else:
            info.key_type = type(key).__name__
    except Exception:  # noqa: BLE001 - unknown (possibly post-quantum) key type
        info.key_type = "unknown (possibly post-quantum)"
