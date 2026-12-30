from __future__ import annotations

import json
from dataclasses import dataclass, field

import httpx

from .auth import TokenProvider
from .config import NodeConfig

JSON_LD = 'application/ld+json'
BODY_PREVIEW_LIMIT = 4000
HIDDEN_HEADERS = frozenset({'authorization', 'cookie', 'set-cookie'})


@dataclass
class Exchange:
    method: str
    url: str
    request_headers: dict
    request_body: str
    status: int
    response_headers: list
    response_body: str

    def as_dict(self) -> dict:
        return {
            'method': self.method,
            'url': self.url,
            'request_headers': self.request_headers,
            'request_body': self.request_body,
            'status': self.status,
            'response_headers': self.response_headers,
            'response_body': self.response_body,
        }


@dataclass
class ExchangeLog:
    exchanges: list[Exchange] = field(default_factory=list)

    def record(self, response: httpx.Response) -> None:
        request = response.request
        self.exchanges.append(Exchange(
            method=request.method,
            url=str(request.url),
            request_headers={k: v for k, v in request.headers.items() if k.lower() not in HIDDEN_HEADERS},
            request_body=_preview(request.content),
            status=response.status_code,
            response_headers=[(k, v) for k, v in response.headers.multi_items() if k.lower() not in HIDDEN_HEADERS],
            response_body=_preview(response.content),
        ))

    def clear(self) -> None:
        self.exchanges.clear()


class Response:
    def __init__(self, raw: httpx.Response):
        self.raw = raw

    @property
    def status(self) -> int:
        return self.raw.status_code

    @property
    def headers(self) -> httpx.Headers:
        return self.raw.headers

    @property
    def body(self) -> bytes:
        return self.raw.content

    @property
    def media_type(self) -> str:
        return parse_media_type(self.raw.headers.get('content-type', ''))[0]

    @property
    def media_type_parameters(self) -> dict:
        return parse_media_type(self.raw.headers.get('content-type', ''))[1]

    def header_values(self, name: str) -> list[str]:
        return self.raw.headers.get_list(name)

    def json(self):
        return json.loads(self.raw.content)

    def __repr__(self) -> str:
        request = self.raw.request
        return f'<{request.method} {request.url} -> {self.status}>'


class NodeClient:
    def __init__(self, config: NodeConfig, tokens: TokenProvider, log: ExchangeLog):
        self.config = config
        self._tokens = tokens
        self._log = log
        self._http = httpx.Client(timeout=config.timeout, verify=config.verify_tls, follow_redirects=False)

    @property
    def json_ld(self) -> str:
        return f'{JSON_LD}; version={self.config.api_version}'

    def authorization(self) -> str:
        return self._tokens.authorization() or ''

    def request(
        self,
        method: str,
        path_or_url: str,
        *,
        json_body=None,
        content: bytes | str | None = None,
        headers: dict | None = None,
        params: dict | None = None,
        authenticated: bool = True,
    ) -> Response:
        merged = {'Accept': self.json_ld}
        if json_body is not None:
            content = json.dumps(json_body)
            merged['Content-Type'] = self.json_ld
        if authenticated:
            authorization = self._tokens.authorization()
            if authorization:
                merged['Authorization'] = authorization
        for name, value in (headers or {}).items():
            if value is None:
                merged.pop(name, None)
            else:
                merged[name] = value
        raw = self._http.request(method, self.config.url(path_or_url), content=content, headers=merged, params=params)
        self._log.record(raw)
        return Response(raw)

    def get(self, path_or_url: str, **kwargs) -> Response:
        return self.request('GET', path_or_url, **kwargs)

    def head(self, path_or_url: str, **kwargs) -> Response:
        return self.request('HEAD', path_or_url, **kwargs)

    def post(self, path_or_url: str, **kwargs) -> Response:
        return self.request('POST', path_or_url, **kwargs)

    def patch(self, path_or_url: str, **kwargs) -> Response:
        return self.request('PATCH', path_or_url, **kwargs)

    def delete(self, path_or_url: str, **kwargs) -> Response:
        return self.request('DELETE', path_or_url, **kwargs)

    def close(self) -> None:
        self._http.close()


def parse_media_type(value: str) -> tuple[str, dict]:
    parts = [part.strip() for part in value.split(';')]
    params = {}
    for part in parts[1:]:
        name, _, raw = part.partition('=')
        if name:
            params[name.strip().lower()] = raw.strip().strip('"')
    return parts[0].lower(), params


def _preview(content: bytes) -> str:
    text = content.decode('utf-8', errors='replace')
    if len(text) > BODY_PREVIEW_LIMIT:
        return text[:BODY_PREVIEW_LIMIT] + f'\n... ({len(text) - BODY_PREVIEW_LIMIT} more characters)'
    return text
