"""Transport security, checked only when base_url is https."""
import socket
import ssl
import warnings
from urllib.parse import urlsplit

import pytest

from onerecord_conformance import requirement


@pytest.fixture(scope='session')
def address(node_config) -> tuple[str, int]:
    parts = urlsplit(node_config.base_url)
    if parts.scheme != 'https':
        pytest.skip('needs an https base_url; this run talks to the node without TLS')
    return parts.hostname, parts.port or 443


def handshake(address: tuple[str, int], minimum: ssl.TLSVersion, maximum: ssl.TLSVersion, timeout: float) -> str:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    # OpenSSL offers nothing below TLS 1.2 at its default security level.
    context.set_ciphers('ALL:@SECLEVEL=0')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', DeprecationWarning)
        context.minimum_version = minimum
        context.maximum_version = maximum
    with socket.create_connection(address, timeout=timeout) as raw, context.wrap_socket(raw, server_hostname=address[0]) as secured:
        return secured.version()


def plain_http_answer(host: str, port: int, timeout: float) -> bytes:
    try:
        with socket.create_connection((host, port), timeout=timeout) as connection:
            connection.sendall(f'GET / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n'.encode())
            return connection.recv(64)
    except (ConnectionError, TimeoutError):
        return b''


@requirement('SEC-TLS-001')
def test_nothing_is_served_without_tls(address, node_config):
    host, port = address
    for plain_port in sorted({port, 80}):
        answer = plain_http_answer(host, plain_port, node_config.timeout)
        status = answer.split(b' ', 2)[1] if answer.startswith(b'HTTP/') else b''
        assert not status.startswith(b'2'), f'plain HTTP on port {plain_port} was answered {answer!r}'


@requirement('SEC-TLS-002')
def test_tls_1_2_or_newer_is_supported(address, node_config):
    version = handshake(address, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3, node_config.timeout)
    assert version in ('TLSv1.2', 'TLSv1.3'), f'the handshake ended with {version}'


@requirement('NOTIF-007')
def test_tls_1_2_is_supported(address, node_config):
    assert handshake(address, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_2, node_config.timeout) == 'TLSv1.2'


@requirement('SEC-TLS-003')
def test_tls_below_1_2_is_refused(address, node_config):
    handshake(address, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3, node_config.timeout)
    with pytest.raises((ssl.SSLError, ConnectionError)):
        handshake(address, ssl.TLSVersion.TLSv1, ssl.TLSVersion.TLSv1_1, node_config.timeout)
