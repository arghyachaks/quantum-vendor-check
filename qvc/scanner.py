"""Live scanner: web and mail endpoints of a vendor."""
from __future__ import annotations

import json
import os
import random
import socket
import struct
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .tls_probe import PQ_GROUPS, fetch_certificate, probe_group

TIMEOUT = float(os.environ.get("QVC_SCAN_TIMEOUT", "6"))


def _classical_control(host: str, port: int, prelude=None) -> dict:
    """Control probe: does the endpoint speak TLS 1.3 at all (x25519 or P-256)?"""
    first = probe_group(host, port, 0x001D, TIMEOUT, prelude=prelude)
    if first["supported"] is False:
        second = probe_group(host, port, 0x0017, TIMEOUT, prelude=prelude)
        if second["supported"]:
            return second
    return first


def web_targets(domains: list[str]) -> list[str]:
    hosts: list[str] = []
    for d in domains:
        d = d.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        if not d:
            continue
        hosts.append(d)
        if not d.startswith("www.") and d.count(".") == 1:
            hosts.append("www." + d)
    return list(dict.fromkeys(hosts))


def scan_web_host(host: str, port: int = 443) -> dict:
    groups = [probe_group(host, port, g, TIMEOUT) for g in PQ_GROUPS]
    classical = _classical_control(host, port)
    cert = fetch_certificate(host, port, TIMEOUT)
    reachable = classical["supported"] is not None or not cert.error
    pq = [g["name"] for g in groups if g["supported"]]
    return {
        "kind": "web", "host": host, "port": port, "reachable": reachable,
        "tls13": bool(classical["supported"]) or cert.tls_version == "TLSv1.3",
        "tls_version": cert.tls_version, "pq_groups": pq, "pq_key_exchange": bool(pq),
        "groups": groups + [classical], "certificate": cert.as_dict(),
    }


# ---------- mail ----------

def mx_lookup(domain: str) -> list[str]:
    hosts = _mx_via_doh(domain)
    if not hosts:
        hosts = _mx_via_udp(domain)
    return hosts


def _mx_via_doh(domain: str) -> list[str]:
    url = f"https://dns.google/resolve?name={domain}&type=MX"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
            data = json.load(r)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for ans in data.get("Answer", []):
        if ans.get("type") == 15:
            pref, host = ans["data"].split()
            rows.append((int(pref), host.rstrip(".")))
    return [h for _, h in sorted(rows)]


def _mx_via_udp(domain: str, server: str = "8.8.8.8") -> list[str]:
    qid = random.randint(0, 0xFFFF)
    q = struct.pack("!HHHHHH", qid, 0x0100, 1, 0, 0, 0)
    for label in domain.split("."):
        q += bytes([len(label)]) + label.encode()
    q += b"\x00" + struct.pack("!HH", 15, 1)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(TIMEOUT)
        s.sendto(q, (server, 53))
        resp, _ = s.recvfrom(4096)
    except OSError:
        return []
    finally:
        s.close()
    try:
        return _parse_mx(resp)
    except (IndexError, struct.error):
        return []


def _read_name(msg: bytes, p: int) -> tuple[str, int]:
    labels, jumped, end = [], False, p
    while True:
        n = msg[p]
        if n & 0xC0 == 0xC0:
            ptr = struct.unpack("!H", msg[p:p + 2])[0] & 0x3FFF
            if not jumped:
                end = p + 2
            jumped, p = True, ptr
            continue
        if n == 0:
            if not jumped:
                end = p + 1
            break
        labels.append(msg[p + 1:p + 1 + n].decode())
        p += 1 + n
    return ".".join(labels), end


def _parse_mx(msg: bytes) -> list[str]:
    qd, an = struct.unpack("!HH", msg[4:8])
    p = 12
    for _ in range(qd):
        _, p = _read_name(msg, p)
        p += 4
    rows = []
    for _ in range(an):
        _, p = _read_name(msg, p)
        rtype, _cls, _ttl, rdlen = struct.unpack("!HHIH", msg[p:p + 10])
        p += 10
        if rtype == 15:
            pref = struct.unpack("!H", msg[p:p + 2])[0]
            host, _ = _read_name(msg, p + 2)
            rows.append((pref, host))
        p += rdlen
    return [h for _, h in sorted(rows)]


def _smtp_starttls(sock: socket.socket) -> None:
    f = sock.makefile("rb")

    def read_reply() -> str:
        line = f.readline().decode(errors="replace")
        while len(line) > 3 and line[3] == "-":
            line = f.readline().decode(errors="replace")
        return line

    if not read_reply().startswith("220"):
        raise ConnectionError("SMTP banner missing")
    sock.sendall(b"EHLO quantum-vendor-check.local\r\n")
    read_reply()
    sock.sendall(b"STARTTLS\r\n")
    if not read_reply().startswith("220"):
        raise ConnectionError("STARTTLS not offered")


def scan_mail_host(host: str) -> dict:
    groups = [probe_group(host, 25, g, TIMEOUT, prelude=_smtp_starttls) for g in (0x11EC, 0x6399)]
    classical = _classical_control(host, 25, prelude=_smtp_starttls)
    cert = fetch_certificate(host, 25, TIMEOUT, prelude=_smtp_starttls)
    pq = [g["name"] for g in groups if g["supported"]]
    reachable = classical["supported"] is not None or not cert.error
    return {
        "kind": "mail", "host": host, "port": 25, "reachable": reachable,
        "tls13": bool(classical["supported"]) or cert.tls_version == "TLSv1.3",
        "tls_version": cert.tls_version, "pq_groups": pq, "pq_key_exchange": bool(pq),
        "groups": groups + [classical], "certificate": cert.as_dict(),
    }


def summarise(endpoints: list[dict]) -> dict:
    reach = [e for e in endpoints if e["reachable"]]
    web = [e for e in reach if e["kind"] == "web"]
    mail = [e for e in reach if e["kind"] == "mail"]
    return {
        "endpoints_scanned": len(endpoints),
        "endpoints_reachable": len(reach),
        "web_pq": sum(e["pq_key_exchange"] for e in web), "web_total": len(web),
        "mail_pq": sum(e["pq_key_exchange"] for e in mail), "mail_total": len(mail),
        "tls12_only": [e["host"] for e in reach if not e["tls13"]],
        "pq_certificates": sum(bool(e["certificate"].get("post_quantum")) for e in reach),
    }


def run_parallel(fn, items, workers: int = 6) -> list:
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(fn, items))
