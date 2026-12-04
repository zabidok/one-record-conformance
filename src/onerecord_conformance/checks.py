from __future__ import annotations

from email.utils import parsedate_to_datetime

from .client import JSON_LD, Response


def expect_status(response: Response, *expected: int) -> None:
    if response.status not in expected:
        wanted = ' or '.join(str(code) for code in expected)
        raise AssertionError(f'{response!r}: expected HTTP {wanted}, got {response.status}')


def expect_header(response: Response, name: str) -> str:
    value = response.headers.get(name)
    if value is None or not value.strip():
        raise AssertionError(f'{response!r}: response header {name} is missing')
    return value


def expect_json_ld(response: Response) -> None:
    value = expect_header(response, 'Content-Type')
    if response.media_type != JSON_LD:
        raise AssertionError(f'{response!r}: Content-Type is {value!r}, expected media type {JSON_LD}')


def expect_http_date(response: Response, name: str) -> None:
    value = expect_header(response, name)
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        parsed = None
    if parsed is None or not value.rstrip().endswith('GMT'):
        raise AssertionError(f'{response!r}: {name} {value!r} is not an HTTP-date such as "Tue, 21 Feb 2023 07:28:00 GMT"')
