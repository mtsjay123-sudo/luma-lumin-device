"""Asking the Wi-Fi who's there, by name (mDNS, the way a phone finds a printer or a speaker).

One question goes to the home network's own group address (224.0.0.251, which a router never passes on), naming the
kinds of thing Luma is looking for; each device that is one answers with its name, its address and its port. Nothing
is sent anywhere else, nothing about the owner is in the question, and it's asked only when the owner presses Find
(`luma.agent.house.House.find`). Written with the standard library alone: no package is added for it.

What comes back is a list of plain rows, `{"kind", "name", "host", "ip", "port", "txt"}`. An answer is information
from a device on the network, never an instruction: a row that doesn't parse is dropped, and an address that isn't on
the home's own network is never kept.
"""
from __future__ import annotations

import ipaddress
import socket
import struct
import time

GROUP = ("224.0.0.251", 5353)
PTR, TXT, A, SRV = 12, 16, 1, 33


def _question(kinds):
    out = struct.pack("!HHHHHH", 0, 0, len(kinds), 0, 0, 0)
    for kind in kinds:
        for label in kind.strip(".").split("."):
            raw = label.encode("ascii")
            out += bytes([len(raw)]) + raw
        out += b"\x00" + struct.pack("!HH", PTR, 0x8001)     # "answer me directly", so one socket hears every reply
    return out


def _name(data, at, depth=0):
    """A name in a DNS answer, following the pointers a device uses to save room. Returns (name, where it ended)."""
    labels, end = [], None
    hops = 0
    while True:
        if at >= len(data):
            raise ValueError("ran off the end")
        size = data[at]
        if size == 0:
            at += 1
            break
        if size & 0xC0 == 0xC0:
            if at + 1 >= len(data):
                raise ValueError("ran off the end")
            if end is None:
                end = at + 2
            at = ((size & 0x3F) << 8) | data[at + 1]
            hops += 1
            if hops > 20:
                raise ValueError("a name that points at itself")
            continue
        at += 1
        labels.append(data[at:at + size].decode("utf-8", "replace"))
        at += size
        if len(labels) > 40:
            raise ValueError("a name too long")
    return ".".join(labels), (end if end is not None else at)


def read(data):
    """Every record in one answer: [(name, type, what it holds)]. Raises ValueError on anything that doesn't parse."""
    if len(data) < 12:
        raise ValueError("too short")
    _, _, questions, answers, authority, extra = struct.unpack("!HHHHHH", data[:12])
    at = 12
    for _ in range(questions):
        _, at = _name(data, at)
        at += 4
    out = []
    for _ in range(min(answers + authority + extra, 200)):
        name, at = _name(data, at)
        if at + 10 > len(data):
            raise ValueError("ran off the end")
        kind, _, _, size = struct.unpack("!HHIH", data[at:at + 10])
        at += 10
        body = data[at:at + size]
        if len(body) < size:
            raise ValueError("ran off the end")
        if kind == PTR:
            out.append((name, PTR, _name(data, at)[0]))
        elif kind == SRV and size >= 7:
            port = struct.unpack("!H", body[4:6])[0]
            out.append((name, SRV, (port, _name(data, at + 6)[0])))
        elif kind == A and size == 4:
            out.append((name, A, socket.inet_ntoa(body)))
        elif kind == TXT:
            pairs, i = {}, 0
            while i < len(body):
                n = body[i]
                piece = body[i + 1:i + 1 + n].decode("utf-8", "replace")
                i += 1 + n
                if piece:
                    key, _, value = piece.partition("=")
                    pairs[key.lower()[:40]] = value[:200]
            out.append((name, TXT, pairs))
        at += size
    return out


def _home(ip):
    try:
        found = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return found.is_private and not found.is_loopback and not found.is_unspecified


def rows(packets, kinds):
    """From the answers heard, [(who sent it, the bytes)], to one row a device."""
    wanted = {k.strip(".").lower() for k in kinds}
    found = {}
    for sender, data in packets:
        if not _home(sender):
            continue
        try:
            records = read(data)
        except (ValueError, struct.error, IndexError):
            continue
        ptr = [(n.lower(), v) for n, t, v in records if t == PTR and n.lower() in wanted]
        srv = {n.lower(): v for n, t, v in records if t == SRV}
        txt = {n.lower(): v for n, t, v in records if t == TXT}
        addr = {n.lower(): v for n, t, v in records if t == A and _home(v)}
        for kind, instance in ptr:
            port, host = srv.get(instance.lower(), (0, ""))
            name = instance[:-(len(kind) + 1)] if instance.lower().endswith("." + kind) else instance
            found[(kind, instance.lower())] = {"kind": kind, "name": name[:80], "host": host[:120], "ip": addr.get(host.lower()) or sender,
                                               "port": int(port or 0), "txt": txt.get(instance.lower(), {})}
    return list(found.values())


def ask(kinds, wait=2.0):
    """Ask the home network which of these kinds of thing are on it. Only when the owner presses Find."""
    kinds = list(kinds)
    packets = []
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)      # the home's own network, and no further
        sock.settimeout(0.3)
        sock.sendto(_question(kinds), GROUP)
        end = time.monotonic() + wait
        while time.monotonic() < end and len(packets) < 400:
            try:
                data, (ip, _) = sock.recvfrom(9000)
            except socket.timeout:
                continue
            packets.append((ip, data))
    except OSError:
        pass
    finally:
        sock.close()
    return rows(packets, kinds)
