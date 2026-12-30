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


@requirement('SEC-TLS-001')
def test_nothing_is_served_without_tls(address, node_config):
    with socket.create_connection(address, timeout=node_config.timeout) as connection:
        connection.sendall(f'GET / HTTP/1.1\r\nHost: {address[0]}\r\nConnection: close\r\n\r\n'.encode())
        try:
            answer = connection.recv(64)
        except ConnectionError:
            answer = b''
    status = answer.split(b' ', 2)[1] if answer.startswith(b'HTTP/') else b''
    assert not status.startswith(b'2'), f'plain HTTP on port {address[1]} was answered {answer!r}'


@requirement('SEC-TLS-002', 'NOTIF-007')
def test_tls_1_2_is_supported(address, node_config):
    assert handshake(address, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_2, node_config.timeout) == 'TLSv1.2'


@requirement('SEC-TLS-003')
def test_tls_below_1_2_is_refused(address, node_config):
    with pytest.raises((ssl.SSLError, ConnectionError)):
        handshake(address, ssl.TLSVersion.TLSv1, ssl.TLSVersion.TLSv1_1, node_config.timeout)
