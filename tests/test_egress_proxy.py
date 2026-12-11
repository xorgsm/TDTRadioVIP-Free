"""Proxy de salida local (core/egress_proxy.py).

Todo corre en loopback: un "servidor remoto" falso en 127.0.0.1 y un
resolvedor inyectado que decide qué nombres están permitidos, así que
ningún test toca la red real.
"""
import ipaddress
import socket
import threading

import pytest

from core import egress_proxy

LOOPBACK = ipaddress.ip_address("127.0.0.1")


class _Upstream:
    """Servidor TCP de una conexión: guarda lo recibido y responde `reply`
    (o devuelve el eco de lo recibido si `reply` es None)."""

    def __init__(self, reply=None):
        self.reply = reply
        self.received = b""
        self.connections = 0
        self._sock = socket.socket()
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(5)
        self._sock.settimeout(5)
        self.port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        try:
            conn, _ = self._sock.accept()
        except OSError:
            return
        self.connections += 1
        with conn:
            conn.settimeout(5)
            data = conn.recv(65536)
            self.received += data
            conn.sendall(data if self.reply is None else self.reply)

    def close(self):
        self._sock.close()
        self._thread.join(timeout=5)


@pytest.fixture
def upstream():
    servers = []

    def make(reply=None):
        server = _Upstream(reply)
        servers.append(server)
        return server

    yield make
    for server in servers:
        server.close()


@pytest.fixture
def proxy():
    """Proxy cuyo resolvedor solo admite 'permitido.test' (-> 127.0.0.1)."""
    instance = egress_proxy.EgressProxy(
        resolve=lambda host: [LOOPBACK] if host == "permitido.test" else []
    )
    url = instance.start()
    yield instance, int(url.rsplit(":", 1)[1])
    instance.stop()


def _send(port, data, *, read_until_close=True):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(data)
        chunks = []
        while True:
            try:
                chunk = conn.recv(65536)
            except socket.timeout:
                break
            if not chunk:
                break
            chunks.append(chunk)
            if not read_until_close:
                break
        return b"".join(chunks)


def test_start_returns_a_loopback_proxy_url(proxy):
    instance, port = proxy
    assert instance.url == f"http://127.0.0.1:{port}"


def test_connect_tunnels_to_an_allowed_host(proxy, upstream):
    _, port = proxy
    server = upstream()
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(f"CONNECT permitido.test:{server.port} HTTP/1.1\r\n\r\n".encode())
        assert conn.recv(1024).startswith(b"HTTP/1.1 200")
        conn.sendall(b"ping")
        assert conn.recv(1024) == b"ping"


def test_connect_to_a_forbidden_host_is_refused_without_connecting(proxy, upstream):
    _, port = proxy
    server = upstream()
    respuesta = _send(port, f"CONNECT 127.0.0.1:{server.port} HTTP/1.1\r\n\r\n".encode())
    assert respuesta.startswith(b"HTTP/1.1 403")
    assert server.connections == 0


def test_plain_http_is_forwarded_in_origin_form_without_proxy_headers(proxy, upstream):
    _, port = proxy
    server = upstream(reply=b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
    respuesta = _send(port, (
        f"GET http://permitido.test:{server.port}/seg.ts?x=1 HTTP/1.1\r\n"
        f"Host: permitido.test:{server.port}\r\n"
        "Proxy-Connection: keep-alive\r\n"
        "Proxy-Authorization: Basic secreto\r\n\r\n"
    ).encode())
    assert respuesta.endswith(b"ok")
    head = server.received.decode()
    assert head.startswith("GET /seg.ts?x=1 HTTP/1.1\r\n")
    assert "Connection: close" in head
    assert "Proxy-" not in head


def test_plain_http_to_a_forbidden_host_is_refused(proxy):
    _, port = proxy
    respuesta = _send(port, b"GET http://169.254.169.254/latest HTTP/1.1\r\nHost: x\r\n\r\n")
    assert respuesta.startswith(b"HTTP/1.1 403")


@pytest.mark.parametrize("request_bytes", [
    b"basura\r\n\r\n",
    b"GET /relativa HTTP/1.1\r\nHost: permitido.test\r\n\r\n",
    b"GET https://permitido.test/ HTTP/1.1\r\n\r\n",
    b"CONNECT permitido.test HTTP/1.1\r\n\r\n",
])
def test_malformed_requests_get_400(proxy, request_bytes):
    _, port = proxy
    assert _send(port, request_bytes).startswith(b"HTTP/1.1 400")


def test_unreachable_upstream_gets_502(proxy):
    _, port = proxy
    with socket.socket() as libre:
        libre.bind(("127.0.0.1", 0))
        puerto_cerrado = libre.getsockname()[1]
    respuesta = _send(port, f"CONNECT permitido.test:{puerto_cerrado} HTTP/1.1\r\n\r\n".encode())
    assert respuesta.startswith(b"HTTP/1.1 502")


def test_default_resolver_uses_net_safety_rules(monkeypatch):
    calls = []
    monkeypatch.setattr(
        egress_proxy.net_safety, "allowed_addresses",
        lambda host, *, allow_private: calls.append((host, allow_private)) or [],
    )
    assert egress_proxy._default_resolve("cdn.example") == []
    assert calls == [("cdn.example", True)]


def test_shared_proxy_url_starts_once_and_is_reused(monkeypatch):
    monkeypatch.setattr(egress_proxy, "_shared", None)
    first = egress_proxy.shared_proxy_url()
    try:
        assert first is not None and first.startswith("http://127.0.0.1:")
        assert egress_proxy.shared_proxy_url() == first
    finally:
        egress_proxy._shared.stop()


def test_shared_proxy_url_is_none_when_the_proxy_cannot_start(monkeypatch):
    monkeypatch.setattr(egress_proxy, "_shared", None)

    def _fail(self):
        raise OSError("sin sockets")

    monkeypatch.setattr(egress_proxy.EgressProxy, "start", _fail)
    assert egress_proxy.shared_proxy_url() is None
