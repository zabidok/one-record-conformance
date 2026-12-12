"""A minimal in-process ONE Record node for testing the framework itself.

It is not a reference implementation: it answers only what the packaged suite asks,
and `defects` switches individual behaviours off to prove the suite notices.
"""
from __future__ import annotations

import base64
import json
import threading
from urllib.parse import parse_qs
import uuid
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = 'test-token'
CLIENT_ID = 'conformance'
CLIENT_SECRET = 'test-secret'
VERSION = '2.3.0'
LAST_MODIFIED = formatdate(0, usegmt=True)


class FakeNode:
    def __init__(self, defects: frozenset[str] = frozenset(), token_organization: str | None = None):
        self.defects = defects
        self.token_organization = token_organization
        self.objects: dict[str, dict] = {}
        self.action_requests: set[str] = set()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), _handler(self))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self.server.server_address[:2]
        return f'http://{host}:{port}'

    @property
    def data_holder(self) -> str:
        return f'{self.base_url}/logistics-objects/data-holder'

    def __enter__(self) -> FakeNode:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


def _handler(node: FakeNode):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            self._dispatch(send_body=True)

        def do_HEAD(self):
            self._dispatch(send_body=False)

        def do_PUT(self):
            self._read_body()
            if self.path == '/':
                self._error(405, 'method not allowed')
            else:
                self._error(404, 'not found')

        def do_POST(self):
            body = self._read_body()
            if self.path == '/token':
                return self._token(body)
            if not self._authenticated():
                return self._error(401, 'unauthorized')
            if self.path == '/subscriptions':
                return self._subscription(json.loads(body or b'{}'))
            if self.path != '/logistics-objects':
                return self._error(404, 'not found')
            object_id = str(uuid.uuid4())
            stored = json.loads(body or b'{}')
            if 'blank-nodes' not in node.defects:
                _name_embedded_objects(stored, f'{node.base_url}/logistics-objects/{object_id}')
            node.objects[object_id] = stored
            self.send_response(201)
            self.send_header('Location', f'{node.base_url}/logistics-objects/{object_id}')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_PATCH(self):
            body = self._read_body()
            if not self._authenticated():
                return self._error(401, 'unauthorized')
            parts = self.path.strip('/').split('/')
            if len(parts) != 2 or parts[0] != 'logistics-objects' or parts[1] not in node.objects:
                return self._error(404, 'not found')
            _apply_change(node.objects[parts[1]], json.loads(body))
            request_id = str(uuid.uuid4())
            node.action_requests.add(request_id)
            self.send_response(201)
            self.send_header('Location', f'{node.base_url}/action-requests/{request_id}')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def _subscription(self, body: dict):
            # The token may subscribe only for the organization it was issued for.
            subscriber = (body.get('api:hasSubscriber') or {}).get('@id')
            if subscriber != (node.token_organization or node.data_holder):
                return self._error(403, 'forbidden')
            request_id = str(uuid.uuid4())
            node.action_requests.add(request_id)
            self.send_response(201)
            self.send_header('Location', f'{node.base_url}/action-requests/{request_id}')
            self.send_header('Type', 'https://onerecord.iata.org/ns/api#SubscriptionRequest')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_DELETE(self):
            if not self._authenticated():
                return self._error(401, 'unauthorized')
            self._error(404, 'not found')

        def _token(self, body: bytes):
            expected = 'Basic ' + base64.b64encode(f'{CLIENT_ID}:{CLIENT_SECRET}'.encode()).decode()
            form = parse_qs(body.decode())
            if self.headers.get('Authorization') != expected or form.get('grant_type') != ['client_credentials']:
                content = b'{"error": "invalid_client"}'
                self.send_response(401)
            else:
                content = json.dumps({'access_token': TOKEN, 'token_type': 'Bearer', 'expires_in': 300}).encode()
                self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _dispatch(self, send_body: bool):
            path = self.path.split('?', 1)[0]
            if 'application/ld+json' not in self.headers.get('Accept', ''):
                return self._error(415, 'unsupported media type', send_body)
            if path == '/':
                return self._server_information(send_body)
            if not self._authenticated():
                return self._error(401, 'unauthorized', send_body)
            parts = path.strip('/').split('/')
            if len(parts) == 2 and parts[0] == 'logistics-objects' and parts[1] in node.objects:
                return self._logistics_object(parts[1], send_body)
            if len(parts) == 2 and parts[0] == 'action-requests' and parts[1] in node.action_requests:
                return self._action_request(parts[1], send_body)
            self._error(404, 'not found', send_body)

        def _server_information(self, send_body: bool):
            body = {
                '@context': {'api': 'https://onerecord.iata.org/ns/api#'},
                '@id': f'{node.base_url}/',
                '@type': 'api:ServerInformation',
                'api:hasSupportedApiVersion': [VERSION],
                'api:hasSupportedLanguage': ['en-US'],
                'api:hasDataHolder': {'@id': node.data_holder},
            }
            headers = {'Last-Modified': LAST_MODIFIED}
            if 'content-language' not in node.defects:
                headers['Content-Language'] = 'en-US'
            self._json_ld(200, body, headers, send_body)

        def _logistics_object(self, object_id: str, send_body: bool):
            body = dict(node.objects[object_id])
            body['@id'] = f'{node.base_url}/logistics-objects/{object_id}'
            if 'drop-property' in node.defects:
                body.pop('cargo:waybillNumber', None)
            if 'drop-type' in node.defects and body.get('@type') == 'cargo:Waybill':
                body.pop('@type')
            if 'drop-waybill-type' in node.defects:
                body.pop('cargo:waybillType', None)
            headers = {
                'Content-Language': 'en-US',
                'Type': 'https://onerecord.iata.org/ns/cargo#Piece',
                'Revision': '1',
                'Latest-Revision': '1',
                'Last-Modified': LAST_MODIFIED,
            }
            self._json_ld(200, body, headers, send_body)

        def _action_request(self, request_id: str, send_body: bool):
            body = {
                '@context': {'api': 'https://onerecord.iata.org/ns/api#'},
                '@id': f'{node.base_url}/action-requests/{request_id}',
                '@type': 'api:ChangeRequest',
                'api:hasRequestStatus': {'@id': 'api:REQUEST_ACCEPTED'},
            }
            self._json_ld(200, body, {'Content-Language': 'en-US'}, send_body)

        def _error(self, status: int, title: str, send_body: bool = True):
            body = {
                '@context': {'api': 'https://onerecord.iata.org/ns/api#'},
                '@type': 'api:Error',
                'api:hasTitle': title,
            }
            self._json_ld(status, body, {'Content-Language': 'en-US'}, send_body)

        def _json_ld(self, status: int, body: dict, headers: dict, send_body: bool):
            content = json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', f'application/ld+json; version={VERSION}')
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            if send_body:
                self.wfile.write(content)

        def _authenticated(self) -> bool:
            if 'authentication' in node.defects:
                return True
            return self.headers.get('Authorization') == f'Bearer {TOKEN}'

        def _read_body(self) -> bytes:
            length = int(self.headers.get('Content-Length') or 0)
            return self.rfile.read(length) if length else b''

    return Handler


def _name_embedded_objects(value, parent: str) -> None:
    """Give every embedded object an @id, as a ONE Record server converts blank nodes to named resources."""
    items = value if isinstance(value, list) else value.values() if isinstance(value, dict) else []
    for item in items:
        if isinstance(item, dict) and '@type' in item and '@value' not in item and '@id' not in item:
            item['@id'] = f'{parent}#{uuid.uuid4()}'
        _name_embedded_objects(item, parent)


def _apply_change(stored: dict, change: dict) -> None:
    """Apply the ADD operations of a change that link logistics objects; the fake accepts every change."""
    for op in change.get('api:hasOperation', []):
        for value in op['api:o']:
            target = {'@id': value['api:hasValue']}
            existing = stored.get(op['api:p'])
            stored[op['api:p']] = target if existing is None else [*(existing if isinstance(existing, list) else [existing]), target]
