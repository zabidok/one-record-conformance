import json
import re
import socket
import ssl
import time
import uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import pytest
from rdflib import RDF, Graph, URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_status
from onerecord_conformance.flows import (
    apply_change,
    change,
    fixture,
    graph,
    latest_revision,
    operation,
    publish,
    utc_stamp,
)
from onerecord_conformance.jsonld import API, CARGO, server_information_values
from test_logistics_events import event, listed, post_event
from test_logistics_objects import goods_descriptions
from test_serialization import piece_with_gross_weight

LANGUAGE_TAG = re.compile(r'^([a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8})*|x(-[a-zA-Z0-9]{1,8})+)$')
DURATION = re.compile(r'^-?P(?=.)(\d+Y)?(\d+M)?(\d+W)?(\d+D)?(T(?=\d)(\d+H)?(\d+M)?(\d+(\.\d+)?S)?)?$')
CARGO_VERSION = re.compile(r'^https://onerecord\.iata\.org/ns/cargo/(\d+)\.(\d+)')
# The latest released cargo ontology at the commit the requirement catalog quotes.
LATEST_CARGO = (3, 2)
XSD_STRING = 'http://www.w3.org/2001/XMLSchema#string'
INTERNAL_ID = re.compile(r'^internal:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')


def unknown_object(node) -> str:
    return node.config.url(f'/logistics-objects/{uuid.uuid4()}')


def node_time(node, lo_uri: str) -> str:
    """Now by the clock of the node, which may differ from the clock of this machine."""
    header = node.get(lo_uri).headers.get('Date')
    return utc_stamp(parsedate_to_datetime(header) if header else datetime.now(timezone.utc))


def sample_responses(node, lo_uri: str) -> list:
    post_event(node, lo_uri)
    return [
        node.get('/'),
        node.get(lo_uri),
        node.get(f'{lo_uri}/logistics-events'),
        node.get(f'{lo_uri}/audit-trail'),
        node.get(unknown_object(node)),
    ]


# Versions, events, HEAD


@requirement('FEAT-001')
def test_every_version_can_be_retrieved(node, logistics_object):
    texts = ['conformance: first version', 'conformance: second version']
    moments = []
    previous = None
    for text in texts:
        operations = [operation('ADD', logistics_object, CARGO.goodsDescription, XSD_STRING, text)]
        if previous:
            operations.insert(0, operation('DELETE', logistics_object, CARGO.goodsDescription, XSD_STRING, previous))
        apply_change(node, logistics_object, change(logistics_object, latest_revision(node, logistics_object), operations))
        previous = text
        time.sleep(1.1)
        moments.append(node_time(node, logistics_object))
        time.sleep(1.1)
    for text, moment in zip(texts, moments):
        found = goods_descriptions(node, logistics_object, at=moment)
        assert text in found, f'at {moment} the object has goodsDescription {found}, expected the version with {text!r}'


@requirement('LO-GET-008')
def test_events_are_read_through_the_logistics_events_endpoint(node, logistics_object):
    created = post_event(node, logistics_object)
    expect_status(node.get(created), 200)
    items, (response, _) = listed(node, logistics_object)
    assert created in items, f'{response!r}: {created} is not listed, the items are {items}'


def raw_exchange(node, method: str, url: str, headers: dict) -> tuple[bytes, bytes]:
    """The head and everything after it, read from the socket: HTTP libraries drop a body after HEAD."""
    parts = urlsplit(url)
    port = parts.port or (443 if parts.scheme == 'https' else 80)
    connection = socket.create_connection((parts.hostname, port), timeout=node.config.timeout)
    if parts.scheme == 'https':
        context = ssl.create_default_context()
        if not node.config.verify_tls:
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        connection = context.wrap_socket(connection, server_hostname=parts.hostname)
    with connection:
        target = parts.path or '/'
        lines = [f'{method} {target} HTTP/1.1', f'Host: {parts.netloc}', 'Connection: close']
        lines += [f'{name}: {value}' for name, value in headers.items()]
        connection.sendall(('\r\n'.join(lines) + '\r\n\r\n').encode())
        received = b''
        while chunk := connection.recv(65536):
            received += chunk
    head, _, rest = received.partition(b'\r\n\r\n')
    return head, rest


@requirement('LO-HEAD-017')
def test_head_returns_no_body(node, logistics_object):
    headers = {'Accept': node.json_ld}
    if node.authorization():
        headers['Authorization'] = node.authorization()
    head, rest = raw_exchange(node, 'HEAD', logistics_object, headers)
    assert head.split(b' ', 2)[1] == b'200', f'HEAD {logistics_object} answered {head.splitlines()[0]!r}'
    assert rest == b'', f'HEAD {logistics_object} sent a body of {len(rest)} bytes'


# Serialization


@requirement('CON-008')
def test_another_rdf_serialization_is_readable(node, logistics_object):
    response = node.get(logistics_object, headers={'Accept': 'text/turtle'})
    if response.status != 200 or response.media_type != 'text/turtle':
        pytest.skip(f'the node offers no Turtle ({response.status} {response.media_type}), which it may')
    data = Graph().parse(data=response.body, format='turtle', publicID=logistics_object)
    assert (URIRef(logistics_object), RDF.type, CARGO.Piece) in data, f'{response!r}: the Turtle does not describe the object'


@requirement('IG-SER-005')
def test_a_document_in_another_language_names_it(node, server_information):
    other = [tag for tag in server_information_values(server_information, API.hasSupportedLanguage) if tag != 'en-US']
    if not other:
        pytest.skip('the node supports en-US only, so no document differs from the default language')
    checked = 0
    for language in other:
        response = node.get(unknown_object(node), headers={'Accept-Language': language})
        returned = response.headers.get('Content-Language')
        if returned in (None, 'en-US'):
            continue
        checked += 1
        context = response.json().get('@context', {})
        entries = context if isinstance(context, list) else [context]
        assert returned in [entry.get('@language') for entry in entries if isinstance(entry, dict)], (
            f'{response!r}: Content-Language is {returned} and @context is {context}, without that @language'
        )
    if not checked:
        pytest.skip(f'the node answered in en-US for {other}')


@requirement('IG-SER-008')
def test_embedded_object_ids_have_the_recommended_form(node):
    uri = publish(node, piece_with_gross_weight())
    ids = [str(v) for v in graph(node.get(uri)).objects(URIRef(uri), CARGO.grossWeight)]
    assert ids and all(INTERNAL_ID.match(i) for i in ids), f'the embedded object ids are {ids}, expected internal:<uuid>'


def large_object(node) -> str:
    """A logistics object well above any size a server may leave uncompressed."""
    piece = fixture('Piece.json')
    piece['cargo:goodsDescription'] = 'conformance compression ' * 500
    return publish(node, piece)


def encodings_used(node) -> set:
    response = node.get(large_object(node), headers={'Accept-Encoding': 'gzip, deflate'})
    expect_status(response, 200)
    return {response.headers.get('Content-Encoding', 'identity')} - {'identity'}


@requirement('IG-SER-019')
def test_responses_are_compressed_when_the_client_accepts_it(node):
    assert encodings_used(node), 'a response of over 10 kB was not compressed for a request with Accept-Encoding: gzip'


@requirement('IG-SER-020')
def test_content_compressions_are_listed(node, server_information):
    listed_encodings = server_information_values(server_information, API.hasSupportedEncoding)
    used = encodings_used(node)
    if not used and not listed_encodings:
        pytest.skip('the node compresses nothing for gzip or deflate and lists nothing, so there is no list to compare')
    assert used <= set(listed_encodings), f'the node compresses with {sorted(used)}, api:hasSupportedEncoding is {listed_encodings}'


@requirement('IG-SER-023')
def test_durations_are_served_in_iso_8601(node):
    predicate = CARGO.totalTransitTime
    body = {
        '@context': {'cargo': str(CARGO)},
        '@type': 'cargo:BookingOption',
        'cargo:bookingTimes': {
            '@type': 'cargo:BookingTimes',
            'cargo:totalTransitTime': {'@type': 'http://www.w3.org/2001/XMLSchema#duration', '@value': 'P1DT12H'},
        },
    }
    response = node.post('/logistics-objects', json_body=body)
    if response.status != 201:
        pytest.skip(f'the node does not take a BookingOption with a duration ({response.status})')
    uri = response.headers['location']
    served = graph(node.get(uri, params={'embedded': 'true'}))
    values = [str(value) for value in served.objects(None, predicate)]
    assert values, f'{uri}: totalTransitTime was accepted and is not served back'
    assert all(DURATION.match(value) for value in values), f'{uri}: durations are served as {values}'


@requirement('IG-SER-029')
def test_language_tags_follow_bcp_47(node, server_information, logistics_object):
    tags = server_information_values(server_information, API.hasSupportedLanguage)
    tags += [r.headers['Content-Language'] for r in sample_responses(node, logistics_object) if 'Content-Language' in r.headers]
    assert tags, 'the node names no language'
    wrong = sorted({tag for tag in tags if not LANGUAGE_TAG.match(tag)})
    assert not wrong, f'not BCP 47 language tags: {wrong}'


@requirement('IG-SER-030')
def test_an_empty_collection_is_explicitly_empty(node, logistics_object):
    items, (response, total) = listed(node, logistics_object)
    assert not items and total == 0, f'{response!r}: an object without events has items {items} and totalItems {total}'


def null_paths(value, path='$') -> list[str]:
    if value is None:
        return [path]
    if isinstance(value, dict):
        return [p for key, item in value.items() if key != '@context' for p in null_paths(item, f'{path}.{key}')]
    if isinstance(value, list):
        return [p for index, item in enumerate(value) for p in null_paths(item, f'{path}[{index}]')]
    return []


@requirement('IG-SER-031')
def test_bodies_have_no_null_values(node, logistics_object):
    for response in sample_responses(node, logistics_object):
        found = null_paths(json.loads(response.body))
        assert not found, f'{response!r}: null values at {found}'


@requirement('IG-DM-003')
def test_the_latest_cargo_ontology_is_supported(server_information):
    versions = server_information_values(server_information, API.hasSupportedOntologyVersion)
    cargo = [(int(m[1]), int(m[2])) for v in versions if (m := CARGO_VERSION.match(v))]
    assert cargo and max(cargo) >= LATEST_CARGO, (
        f'api:hasSupportedOntologyVersion is {versions}, expected cargo {LATEST_CARGO[0]}.{LATEST_CARGO[1]} or later'
    )


# Errors and languages


def error_values(response, predicate) -> list[str]:
    data = graph(response)
    return [
        str(value)
        for error in data.subjects(RDF.type, API.Error)
        for subject in [error, *data.objects(error, API.hasErrorDetail)]
        for value in data.objects(subject, predicate)
    ]


@requirement('IG-ERR-002')
def test_the_title_of_a_problem_does_not_change(node):
    first, second = node.get(unknown_object(node)), node.get(unknown_object(node))
    expect_status(first, 404)
    expect_status(second, 404)
    titles = error_values(first, API.hasTitle), error_values(second, API.hasTitle)
    assert titles[0] and titles[0] == titles[1], f'the same problem has the titles {titles}'


@requirement('IG-ERR-005')
def test_an_error_about_a_resource_names_it(node):
    uri = unknown_object(node)
    response = node.get(uri)
    expect_status(response, 404)
    named = error_values(response, API.hasResource)
    assert uri in named, f'{response!r}: hasResource is {named or "absent"}, expected {uri}'


@requirement('IG-I18N-001')
def test_a_requested_supported_language_is_returned(node, server_information):
    languages = server_information_values(server_information, API.hasSupportedLanguage)
    assert languages, 'api:hasSupportedLanguage is missing'
    for language in languages:
        response = node.get(unknown_object(node), headers={'Accept-Language': language})
        assert expect_header(response, 'Content-Language') == language, (
            f'{response!r}: asked for {language}, Content-Language is {response.headers.get("Content-Language")}'
        )


# Server information


@requirement('SI-005')
def test_an_invalid_token_is_rejected_at_the_root(node):
    expect_status(node.get('/', headers={'Authorization': 'Bearer conformance-invalid-token'}), 401)


# Subscriptions and notifications, the node's own side


@requirement('NOTIF-004')
def test_notification_endpoint_expects_a_notification(node):
    expect_status(node.post('/notifications', json_body=fixture('Piece.json')), 400)


@requirement('SUB-001')
def test_a_subscription_cannot_be_changed(node, server_information, logistics_object):
    from test_subscriptions import subscription
    subscriber = node.config.organization or server_information_values(server_information, API.hasDataHolder)[0]
    created = node.post('/subscriptions', json_body=subscription(subscriber, logistics_object))
    expect_status(created, 201)
    location = expect_header(created, 'Location')
    before = node.get(location)
    expect_status(before, 200)
    def topics() -> set:
        return {str(v) for v in graph(node.get(location)).objects(None, API.hasTopic)}

    original = topics()
    changed = subscription(subscriber, str(CARGO.Shipment), topic_type='LOGISTICS_OBJECT_TYPE')
    for method in ('PUT', 'PATCH'):
        response = node.request(method, location, json_body=changed)
        assert response.status >= 400, f'{response!r}: the node took a changed subscription'
    assert topics() == original, f'the topics of the subscription were {original} and are now {topics()}'
