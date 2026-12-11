"""
Proxy HTTP local que filtra a dónde se conecta yt-dlp (y el ffmpeg que
lanza, que recibe el mismo proxy con -http_proxy).

La app valida la URL que pega el usuario y sigue antes su cadena de
redirecciones (ver core.downloader.redirect_chain_is_safe), pero eso es
solo una sonda: el servidor puede responder distinto a yt-dlp, y un
manifiesto HLS puede pedir segmentos o claves en http://127.0.0.1:PUERTO/
o en los metadatos de la nube (169.254.169.254). Con todo el tráfico de
yt-dlp pasando por aquí, cada conexión se comprueba con las mismas reglas
que el resto de descargas (core.net_safety, red local permitida) y se
abre contra la IP ya validada -- nunca volviendo a resolver el nombre, que
es lo que permitiría un rebinding de DNS.

Solo escucha en 127.0.0.1. Admite CONNECT (HTTPS) y peticiones HTTP en
forma absoluta; cada conexión al cliente sirve una sola petición
("Connection: close"), que es lo que esperan yt-dlp y ffmpeg de un proxy.

Coder By X@R
"""
import select
import socket
import socketserver
import threading
from typing import Callable, Optional
from urllib.parse import urlsplit

from core import net_safety
from core.logger import get_logger

log = get_logger(__name__)

# Una cabecera de petición real ocupa unos cientos de bytes.
MAX_HEAD_BYTES = 64 * 1024
CONNECT_TIMEOUT_SECONDS = 15
# Sin tráfico en ningún sentido durante este tiempo, se corta el túnel.
IDLE_TIMEOUT_SECONDS = 120
_CHUNK_SIZE = 64 * 1024
# Cabeceras de salto a salto: no se reenvían al servidor de destino
# (Proxy-Authorization, si la hubiera, nunca debe salir de este equipo).
_HOP_BY_HOP_HEADERS = frozenset({b"connection", b"keep-alive"})


def _default_resolve(host: str) -> list:
    return net_safety.allowed_addresses(host, allow_private=True)


def _reply(conn: socket.socket, status: str) -> None:
    try:
        conn.sendall(
            f"HTTP/1.1 {status}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode("ascii")
        )
    except OSError:
        pass


def _read_head(conn: socket.socket) -> tuple:
    """(cabecera, bytes ya leídos tras ella). ValueError si no llega una
    cabecera completa dentro de MAX_HEAD_BYTES."""
    buffer = b""
    while b"\r\n\r\n" not in buffer:
        chunk = conn.recv(_CHUNK_SIZE)
        if not chunk:
            raise ValueError("Conexión cerrada antes de terminar la cabecera")
        buffer += chunk
        if len(buffer) > MAX_HEAD_BYTES and b"\r\n\r\n" not in buffer:
            raise ValueError("Cabecera demasiado grande")
    head, rest = buffer.split(b"\r\n\r\n", 1)
    return head, rest


def _relay(a: socket.socket, b: socket.socket) -> None:
    """Copia bytes en ambos sentidos hasta que uno cierra o pasa
    IDLE_TIMEOUT_SECONDS sin tráfico."""
    sockets = [a, b]
    while True:
        readable, _, failed = select.select(sockets, [], sockets, IDLE_TIMEOUT_SECONDS)
        if failed or not readable:
            return
        for source in readable:
            data = source.recv(_CHUNK_SIZE)
            if not data:
                return
            (b if source is a else a).sendall(data)


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        client = self.request
        client.settimeout(IDLE_TIMEOUT_SECONDS)
        try:
            head, rest = _read_head(client)
        except (OSError, ValueError):
            _reply(client, "400 Bad Request")
            return
        lines = head.split(b"\r\n")
        parts = lines[0].split(b" ")
        if len(parts) != 3:
            _reply(client, "400 Bad Request")
            return
        method, target, version = parts
        try:
            if method.upper() == b"CONNECT":
                self._connect(client, target.decode("ascii"), rest)
            else:
                self._forward(client, method, target.decode("ascii"), version, lines[1:], rest)
        except (UnicodeDecodeError, ValueError):
            _reply(client, "400 Bad Request")

    def _open_upstream(self, client, host: str, port: int) -> Optional[socket.socket]:
        addresses = self.server.resolve(host)
        if not addresses:
            log.warning("Proxy de salida: destino no permitido %s:%s", host, port)
            _reply(client, "403 Forbidden")
            return None
        for ip in addresses:
            try:
                upstream = socket.create_connection((str(ip), port), timeout=CONNECT_TIMEOUT_SECONDS)
            except OSError:
                continue
            upstream.settimeout(IDLE_TIMEOUT_SECONDS)
            return upstream
        _reply(client, "502 Bad Gateway")
        return None

    def _connect(self, client, target: str, rest: bytes) -> None:
        parts = urlsplit(f"//{target}")
        host, port = parts.hostname, parts.port  # .port lanza ValueError si no es válido
        if not host or port is None:
            raise ValueError("CONNECT sin host:puerto")
        upstream = self._open_upstream(client, host, port)
        if upstream is None:
            return
        with upstream:
            client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            if rest:
                upstream.sendall(rest)
            _relay(client, upstream)

    def _forward(self, client, method, target: str, version, header_lines, rest: bytes) -> None:
        parts = urlsplit(target)
        # Solo http:// en forma absoluta: HTTPS llega siempre por CONNECT.
        if parts.scheme.lower() != "http" or not parts.hostname:
            raise ValueError("Petición de proxy no válida")
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        headers = [
            line for line in header_lines
            if not (
                (name := line.split(b":", 1)[0].strip().lower()) in _HOP_BY_HOP_HEADERS
                or name.startswith(b"proxy-")
            )
        ]
        head = b"\r\n".join(
            [method + b" " + path.encode("ascii") + b" " + version, *headers, b"Connection: close"]
        )
        upstream = self._open_upstream(client, parts.hostname, parts.port or 80)
        if upstream is None:
            return
        with upstream:
            upstream.sendall(head + b"\r\n\r\n" + rest)
            _relay(client, upstream)


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    block_on_close = False

    def __init__(self, resolve):
        self.resolve = resolve
        super().__init__(("127.0.0.1", 0), _Handler)


class EgressProxy:
    """Un proxy en 127.0.0.1 con puerto libre elegido por el sistema."""

    def __init__(self, resolve: Callable[[str], list] = _default_resolve):
        self._resolve = resolve
        self._server: Optional[_Server] = None
        self.url: Optional[str] = None

    def start(self) -> str:
        self._server = _Server(self._resolve)
        port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{port}"
        return self.url

    def stop(self) -> None:
        server, self._server = self._server, None
        if server is not None:
            server.shutdown()
            server.server_close()


_shared: Optional[EgressProxy] = None
_shared_lock = threading.Lock()


def shared_proxy_url() -> Optional[str]:
    """URL del proxy compartido por todas las descargas, arrancándolo la
    primera vez. None si no se pudo arrancar: quien llama debe negarse a
    descargar (core/downloader.py lo hace), porque sin proxy no hay filtro
    para las redirecciones ni los segmentos que la comprobación previa no ve."""
    global _shared
    with _shared_lock:
        if _shared is None:
            proxy = EgressProxy()
            try:
                proxy.start()
            except OSError:
                log.warning("No se pudo arrancar el proxy de salida; se descarga sin él", exc_info=True)
                return None
            _shared = proxy
        return _shared.url
