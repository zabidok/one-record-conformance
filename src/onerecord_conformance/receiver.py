"""An HTTP server the suite runs so that the node under test has a subscriber to deliver to."""
from __future__ import annotations

import gzip
import json
import threading
import time
import zlib
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from rdflib import RDF, Graph

from .jsonld import API, JsonLdError, parse


@dataclass
class Delivery:
    path: str
    headers: dict
    body: bytes
    accepted: bool
    received_at: float

    @property
    def graph(self) -> Graph:
        try:
            return parse(self.body)
        except JsonLdError:
            return Graph()

    def is_about(self, logistics_object: str) -> bool:
        return any(str(value) == logistics_object for value in self.graph.objects(None, API.hasLogisticsObject))

    @property
    def event_types(self) -> list[str]:
        graph = self.graph
        notifications = list(graph.subjects(RDF.type, API.Notification))
        return [str(v) for n in notifications for v in graph.objects(n, API.hasEventType)]


class NotificationReceiver:
    def __init__(self, host: str, port: int):
        self.deliveries: list[Delivery] = []
        self.refuse_until = 0.0
        self._changed = threading.Condition()
        self._server = ThreadingHTTPServer((host, port), _handler(self))
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def port(self) -> int:
        return self._server.server_address[1]

    def refuse_for(self, seconds: float) -> None:
        """Answer every notification with 503 for this long, as an unavailable subscriber does."""
        self.refuse_until = time.monotonic() + seconds

    def record(self, path: str, headers: dict, body: bytes) -> bool:
        with self._changed:
            accepted = time.monotonic() >= self.refuse_until
            self.deliveries.append(Delivery(path, headers, body, accepted, time.monotonic()))
            self._changed.notify_all()
        return accepted

    def wait_for(self, matches, timeout: float) -> Delivery | None:
        deadline = time.monotonic() + timeout
        with self._changed:
            while True:
                for delivery in self.deliveries:
                    if matches(delivery):
                        return delivery
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._changed.wait(remaining)

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def _handler(receiver: NotificationReceiver):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            body = self._body()
            if self.path.rstrip('/').endswith('/token'):
                return self._json(200, {'access_token': 'conformance-receiver', 'token_type': 'Bearer', 'expires_in': 3600})
            if not self.path.rstrip('/').endswith('/notifications'):
                return self._empty(404)
            accepted = receiver.record(self.path, {k.lower(): v for k, v in self.headers.items()}, body)
            self._empty(204 if accepted else 503)

        def _body(self) -> bytes:
            if 'chunked' in (self.headers.get('Transfer-Encoding') or '').lower():
                chunks = []
                while size := int(self.rfile.readline().split(b';')[0].strip() or b'0', 16):
                    chunks.append(self.rfile.read(size))
                    self.rfile.readline()
                while self.rfile.readline().strip():
                    pass
                body = b''.join(chunks)
            else:
                body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
            encoding = (self.headers.get('Content-Encoding') or '').lower()
            if encoding == 'gzip':
                return gzip.decompress(body)
            return zlib.decompress(body) if encoding == 'deflate' else body

        def _empty(self, status: int):
            self.send_response(status)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def _json(self, status: int, payload: dict):
            content = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    return Handler
