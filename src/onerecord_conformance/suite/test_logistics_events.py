import time
import uuid
from datetime import datetime, timezone

import pytest
from rdflib import RDF, URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_http_date, expect_json_ld, expect_status
from onerecord_conformance.flows import fixture, graph, publish, utc_stamp
from onerecord_conformance.jsonld import API, CARGO

STATUS_CODES = 'https://onerecord.iata.org/ns/code-lists/StatusCode#'
XSD_DATETIME = 'http://www.w3.org/2001/XMLSchema#dateTime'


def event(lo_uri, code: str = 'DEP', event_date: str | None = '2024-03-01T10:00:00Z') -> dict:
    body = {
        '@context': {'cargo': str(CARGO)},
        '@type': 'cargo:LogisticsEvent',
        'cargo:eventCode': {'@id': STATUS_CODES + code},
        'cargo:eventName': f'conformance test event {code}',
        'cargo:creationDate': {'@type': XSD_DATETIME, '@value': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')},
        'cargo:eventFor': [{'@id': uri} for uri in lo_uri] if isinstance(lo_uri, list) else {'@id': lo_uri},
    }
    if event_date is not None:
        body['cargo:eventDate'] = {'@type': XSD_DATETIME, '@value': event_date}
    return body


def post_event(node, lo_uri: str, **kwargs) -> str:
    response = node.post(f'{lo_uri}/logistics-events', json_body=event(lo_uri, **kwargs))
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(f'could not create a logistics event to set up the test: POST answered {response.status}', pytrace=False)
    return location


def listed(node, lo_uri: str, **params) -> tuple[list[str], object]:
    response = node.get(f'{lo_uri}/logistics-events', params=params or None)
    expect_status(response, 200)
    data = graph(response)
    collection = URIRef(f'{lo_uri}/logistics-events')
    items = [str(item) for item in data.objects(collection, API.hasItem)]
    totals = [int(t) for t in data.objects(collection, API.hasTotalItems)]
    return items, (response, totals[0] if totals else None)


def body_order(response, uris: list[str]) -> list[str]:
    """Items of a JSON-LD array keep their order only in the serialization, so read it from the body."""
    text = response.body.decode('utf-8').replace('\\/', '/')
    positions = {uri: text.find(f'"{uri}"') for uri in uris}
    return sorted((u for u in uris if positions[u] >= 0), key=positions.get)


@pytest.fixture
def logistics_event(node, logistics_object) -> tuple[str, str]:
    return logistics_object, post_event(node, logistics_object)


@pytest.fixture
def two_events(node, logistics_object):
    """Two events of one object, created a few seconds apart; returns (object, first, second, stamp between)."""
    first = post_event(node, logistics_object, code='FOH', event_date='2023-01-01T00:00:00Z')
    time.sleep(1.1)
    between = utc_stamp(datetime.now(timezone.utc))
    time.sleep(1.1)
    second = post_event(node, logistics_object, code='DEP', event_date='2024-01-01T00:00:00Z')
    return logistics_object, first, second, between


# Create


@requirement('LE-CREATE-003')
def test_create_event_returns_201(node, logistics_object):
    expect_status(node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object)), 201)


@requirement('LE-CREATE-010', 'LE-003')
def test_create_event_returns_its_location_under_the_object(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object))
    expect_status(response, 201)
    location = expect_header(response, 'Location')
    assert location.startswith(f'{logistics_object}/logistics-events/') and len(location) > len(logistics_object) + 19, (
        f'{response!r}: Location {location} is not {logistics_object}/logistics-events/{{logisticsEventId}}'
    )


@requirement('LE-CREATE-011')
def test_create_event_returns_the_type(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object))
    expect_status(response, 201)
    expected = str(CARGO.LogisticsEvent)
    assert expect_header(response, 'Type') == expected, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {expected}'


@requirement('LE-CREATE-004')
def test_create_event_rejects_another_class(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', json_body=fixture('Piece.json'))
    expect_status(response, 400)


@requirement('LE-005', 'LE-CREATE-004')
def test_create_event_requires_an_event_date(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object, event_date=None))
    expect_status(response, 400)


@pytest.mark.parametrize('event_date', ['2024-03-01T10:00:00Z', '2024-03-01T10:00:00.250Z', '2024-03-01T10:00:00+00:00'])
@requirement('IG-SER-021')
def test_create_event_accepts_rfc3339_utc_date_times(node, logistics_object, event_date):
    created = node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object, event_date=event_date))
    expect_status(created, 201)
    location = expect_header(created, 'Location')
    response = node.get(location)
    expect_status(response, 200)
    # RFC 3339 makes fractional seconds optional and asks nothing of their precision, so the instant is compared to the second.
    values = [datetime.fromisoformat(str(v)).replace(microsecond=0) for v in graph(response).objects(URIRef(location), CARGO.eventDate)]
    expected = datetime.fromisoformat(event_date).replace(microsecond=0)
    assert values == [expected], f'{response!r}: eventDate came back as {values}, sent {event_date!r}'


@requirement('LE-CREATE-005')
def test_create_event_without_authentication_is_rejected(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object), authenticated=False)
    expect_status(response, 401)


@requirement('LE-CREATE-001', 'LE-CREATE-007')
def test_create_event_for_an_unknown_object_is_not_found(node):
    unknown = node.config.url(f'/logistics-objects/{uuid.uuid4()}')
    expect_status(node.post(f'{unknown}/logistics-events', json_body=event(unknown)), 404)


@requirement('LE-CREATE-008')
def test_create_event_with_an_unsupported_content_type_is_rejected(node, logistics_object):
    response = node.post(f'{logistics_object}/logistics-events', content='DEP', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


@requirement('LE-006')
def test_events_get_distinct_ids(node, logistics_object):
    first, second = post_event(node, logistics_object), post_event(node, logistics_object)
    assert first != second, f'two events of {logistics_object} share the URI {first}'


@requirement('LE-004')
def test_event_is_linked_to_exactly_its_object(node, logistics_event):
    lo, uri = logistics_event
    response = node.get(uri)
    expect_status(response, 200)
    targets = [str(t) for t in graph(response).objects(URIRef(uri), CARGO.eventFor)]
    assert targets == [lo], f'{response!r}: cargo:eventFor is {targets}, expected exactly [{lo}]'


@pytest.mark.parametrize('method', ['PATCH', 'PUT', 'DELETE'])
@requirement('LE-001', 'LE-002')
def test_event_cannot_be_changed_or_deleted(node, logistics_event, method):
    _, uri = logistics_event
    before = node.get(uri)
    expect_status(before, 200)
    body = event(uri, code='FOH') if method != 'DELETE' else None
    response = node.request(method, uri, json_body=body)
    assert response.status >= 400, f'{response!r}: {method} of an immutable event was accepted'
    after = node.get(uri)
    expect_status(after, 200)
    assert set(graph(after)) == set(graph(before)), f'{after!r}: the event changed after {method}'


# Get one


@requirement('LE-GET-001', 'LE-GET-002', 'LE-GET-004', 'LE-GET-008')
def test_get_event_returns_it(node, logistics_event):
    _, uri = logistics_event
    response = node.get(uri)
    expect_status(response, 200)
    types = set(graph(response).objects(URIRef(uri), RDF.type))
    assert CARGO.LogisticsEvent in types, f'{response!r}: the body has no node {uri} of type cargo:LogisticsEvent'


@requirement('LE-GET-005')
def test_get_event_has_json_ld_content_type(node, logistics_event):
    response = node.get(logistics_event[1])
    expect_status(response, 200)
    expect_json_ld(response)


@requirement('LE-GET-006')
def test_get_event_has_content_language(node, logistics_event):
    response = node.get(logistics_event[1])
    expect_status(response, 200)
    expect_header(response, 'Content-Language')


@requirement('LE-GET-007')
def test_get_event_has_last_modified(node, logistics_event):
    response = node.get(logistics_event[1])
    expect_status(response, 200)
    expect_http_date(response, 'Last-Modified')


@requirement('LE-GET-011')
def test_get_event_without_authentication_is_rejected(node, logistics_event):
    expect_status(node.get(logistics_event[1], authenticated=False), 401)


@requirement('LE-GET-012')
def test_get_event_by_another_organization_is_forbidden(other_node, logistics_event):
    expect_status(other_node.get(logistics_event[1]), 403)


@requirement('LE-GET-013')
def test_get_unknown_event_is_not_found(node, logistics_object):
    expect_status(node.get(f'{logistics_object}/logistics-events/{uuid.uuid4()}'), 404)


# List


@requirement('LE-LIST-011', 'LE-LIST-017')
def test_list_lists_the_events(node, two_events):
    lo, first, second, _ = two_events
    items, _ = listed(node, lo)
    assert {first, second} <= set(items), f'the list of {lo} is {items}, expected {first} and {second} in it'


@requirement('LE-LIST-012')
def test_list_id_is_the_endpoint(node, logistics_event):
    lo, _ = logistics_event
    response = node.get(f'{lo}/logistics-events')
    expect_status(response, 200)
    collections = [str(s) for s in graph(response).subjects(RDF.type, API.Collection)]
    assert collections == [f'{lo}/logistics-events'], f'{response!r}: api:Collection ids are {collections}'


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('LE-LIST-013')),
    pytest.param('content-language', marks=requirement('LE-LIST-014')),
    pytest.param('last-modified', marks=requirement('LE-LIST-015')),
])
def test_list_has_header(node, logistics_event, check):
    response = node.get(f'{logistics_event[0]}/logistics-events')
    expect_status(response, 200)
    if check == 'content-type':
        expect_json_ld(response)
    elif check == 'content-language':
        expect_header(response, 'Content-Language')
    else:
        expect_http_date(response, 'Last-Modified')


@requirement('LE-LIST-016')
def test_list_last_modified_moves_with_a_new_event(node, logistics_event):
    lo, _ = logistics_event
    before = node.get(f'{lo}/logistics-events')
    expect_status(before, 200)
    time.sleep(1.1)
    post_event(node, lo)
    after = node.get(f'{lo}/logistics-events')
    expect_status(after, 200)
    assert after.headers.get('Last-Modified') != before.headers.get('Last-Modified'), (
        f'{after!r}: Last-Modified stayed {after.headers.get("Last-Modified")!r} after a new event'
    )


@pytest.mark.parametrize('value', ['DEP', STATUS_CODES + 'DEP'])
@requirement('LE-LIST-002', 'LE-LIST-010')
def test_list_filters_by_event_code(node, two_events, value):
    lo, first, second, _ = two_events
    items, _ = listed(node, lo, **{'event-code': value})
    assert second in items and first not in items, f'event-code={value} listed {items}, expected {second} and not {first}'


@requirement('LE-LIST-002')
def test_list_filters_by_several_event_codes(node, two_events):
    lo, first, second, _ = two_events
    items, _ = listed(node, lo, **{'event-code': 'DEP,FOH'})
    assert {first, second} <= set(items), f'event-code=DEP,FOH listed {items}, expected both events'


@requirement('LE-LIST-003')
def test_list_filters_by_created_after(node, two_events):
    lo, first, second, between = two_events
    items, _ = listed(node, lo, **{'created-after': between})
    assert second in items and first not in items, f'created-after={between} listed {items}'


@requirement('LE-LIST-004')
def test_list_filters_by_created_before(node, two_events):
    lo, first, second, between = two_events
    items, _ = listed(node, lo, **{'created-before': between})
    assert first in items and second not in items, f'created-before={between} listed {items}'


@requirement('LE-LIST-005')
def test_list_filters_by_occurred_after(node, two_events):
    lo, first, second, _ = two_events
    items, _ = listed(node, lo, **{'occurred-after': '20230601T000000Z'})
    assert second in items and first not in items, f'occurred-after=20230601T000000Z listed {items}'


@requirement('LE-LIST-006')
def test_list_filters_by_occurred_before(node, two_events):
    lo, first, second, _ = two_events
    items, _ = listed(node, lo, **{'occurred-before': '20230601T000000Z'})
    assert first in items and second not in items, f'occurred-before=20230601T000000Z listed {items}'


@pytest.mark.parametrize('sort, newest_first', [('ASC-eventDate', False), ('DESC-eventDate', True),
                                                ('ASC-creationDate', False), ('DESC-creationDate', True)])
@requirement('LE-LIST-007')
def test_list_sorts(node, two_events, sort, newest_first):
    lo, first, second, _ = two_events
    response = node.get(f'{lo}/logistics-events', params={'sort': sort})
    expect_status(response, 200)
    expected = [second, first] if newest_first else [first, second]
    assert body_order(response, [first, second]) == expected, f'{response!r}: sort={sort} did not order the events as {expected}'


@requirement('LE-LIST-008')
def test_list_limit(node, two_events):
    lo, first, second, _ = two_events
    items, (response, total) = listed(node, lo, limit='1')
    assert len(items) == 1, f'{response!r}: limit=1 returned {len(items)} events'
    assert total == 2, f'{response!r}: api:hasTotalItems is {total}, expected 2, the count without pagination'


@requirement('LE-LIST-009')
def test_list_skip(node, two_events):
    lo, first, second, _ = two_events
    all_items, _ = listed(node, lo, sort='ASC-creationDate')
    skipped, (response, _) = listed(node, lo, sort='ASC-creationDate', skip='1')
    assert skipped == [i for i in all_items if i != first], f'{response!r}: skip=1 returned {skipped}'


@requirement('LE-LIST-020')
def test_list_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.get(f'{logistics_object}/logistics-events', authenticated=False), 401)


@requirement('LE-LIST-021')
def test_list_by_another_organization_is_forbidden(other_node, logistics_object):
    expect_status(other_node.get(f'{logistics_object}/logistics-events'), 403)


# Metadata


@requirement('LE-HEAD-010', 'LE-HEAD-016')
def test_head_of_the_list_succeeds(node, logistics_event):
    expect_status(node.head(f'{logistics_event[0]}/logistics-events'), 200)


@pytest.mark.parametrize('parameter, value', [
    pytest.param('event-code', 'DEP', marks=requirement('LE-HEAD-002')),
    pytest.param('created-after', '20190926T075830Z', marks=requirement('LE-HEAD-003')),
    pytest.param('created-before', '20990926T075830Z', marks=requirement('LE-HEAD-004')),
    pytest.param('occurred-after', '20190926T075830Z', marks=requirement('LE-HEAD-005')),
    pytest.param('occurred-before', '20990926T075830Z', marks=requirement('LE-HEAD-006')),
    pytest.param('sort', 'DESC-eventDate', marks=requirement('LE-HEAD-007')),
    pytest.param('limit', '2', marks=requirement('LE-HEAD-008')),
    pytest.param('skip', '1', marks=requirement('LE-HEAD-009')),
])
def test_head_of_the_list_accepts_the_query_parameter(node, logistics_event, parameter, value):
    expect_status(node.head(f'{logistics_event[0]}/logistics-events', params={parameter: value}), 200)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('LE-HEAD-011')),
    pytest.param('content-language', marks=requirement('LE-HEAD-012', 'LE-HEAD-013')),
    pytest.param('last-modified', marks=requirement('LE-HEAD-014')),
])
def test_head_of_the_list_has_header(node, logistics_event, check):
    response = node.head(f'{logistics_event[0]}/logistics-events')
    expect_status(response, 200)
    if check == 'content-type':
        expect_json_ld(response)
    elif check == 'content-language':
        expect_header(response, 'Content-Language')
    else:
        expect_http_date(response, 'Last-Modified')


@requirement('LE-HEAD-019')
def test_head_of_the_list_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.head(f'{logistics_object}/logistics-events', authenticated=False), 401)


@requirement('LE-HEAD-020')
def test_head_of_the_list_by_another_organization_is_forbidden(other_node, logistics_object):
    expect_status(other_node.head(f'{logistics_object}/logistics-events'), 403)


@requirement('LE-HEAD-021')
def test_head_of_the_list_of_an_unknown_object_is_not_found(node):
    expect_status(node.head(f'/logistics-objects/{uuid.uuid4()}/logistics-events'), 404)


# One event for several objects (optional endpoint)


@pytest.fixture
def bulk(node):
    """POST /logistics-events; skips the test when the server does not offer the optional endpoint."""
    def post(body, **kwargs):
        response = node.post('/logistics-events', json_body=body, **kwargs)
        if response.status in (404, 405, 501):
            pytest.skip(f'POST /logistics-events answered {response.status}: the optional multi-target endpoint is not offered')
        return response
    return post


def creation_results(response) -> list[dict]:
    data = graph(response)
    roots = list(data.subjects(RDF.type, API.MultiStatusResponse))
    assert roots, f'{response!r}: the body has no api:MultiStatusResponse'
    return [
        {
            'object': [str(v) for v in data.objects(entry, API.hasLogisticsObject)],
            'status': [int(v) for v in data.objects(entry, API.hasHTTPStatus)],
            'event': [str(v) for v in data.objects(entry, API.hasLogisticsEvent)],
            'error': list(data.objects(entry, API.hasError)),
        }
        for entry in data.objects(roots[0], API.hasCreationResult)
    ]


def result_for(results: list[dict], target: str) -> dict:
    return next((r for r in results if r['object'] == [target]), {})


@requirement('LE-BULK-012', 'LE-BULK-017', 'LE-BULK-003')
def test_bulk_event_is_created_for_every_object(node, bulk):
    targets = [publish(node, fixture('Piece.json')) for _ in range(2)]
    response = bulk(event(targets))
    expect_status(response, 207)
    results = creation_results(response)
    for target in targets:
        assert result_for(results, target).get('status') == [201], f'{response!r}: {target} has no 201 result'


@pytest.mark.parametrize('field', [
    pytest.param('status', marks=requirement('LE-BULK-019')),
    pytest.param('object', marks=requirement('LE-BULK-020')),
    pytest.param('event', marks=requirement('LE-BULK-021')),
])
def test_bulk_creation_result_entries(node, bulk, field):
    known = [publish(node, fixture('Piece.json')) for _ in range(2)]
    unknown = node.config.url(f'/logistics-objects/{uuid.uuid4()}')
    response = bulk(event([*known, unknown]))
    expect_status(response, 207)
    results = creation_results(response)
    assert len(results) == 3, f'{response!r}: {len(results)} api:hasCreationResult entries for 3 targets'
    for entry in results:
        if field == 'object':
            assert len(entry['object']) == 1, f'{response!r}: an entry has api:hasLogisticsObject {entry["object"]}'
        if field == 'status':
            assert len(entry['status']) == 1, f'{response!r}: an entry has api:hasHTTPStatus {entry["status"]}'
        if field == 'event':
            expected = 1 if entry['status'] == [201] else 0
            assert len(entry['event']) == expected, (
                f'{response!r}: an entry with status {entry["status"]} has api:hasLogisticsEvent {entry["event"]}'
            )
    if field == 'event':
        for entry in results:
            for created in entry['event']:
                expect_status(node.get(created), 200)


@requirement('LE-BULK-004', 'LE-BULK-018', 'LE-BULK-022')
def test_bulk_unknown_object_does_not_fail_the_others(node, bulk):
    known = publish(node, fixture('Piece.json'))
    unknown = node.config.url(f'/logistics-objects/{uuid.uuid4()}')
    response = bulk(event([known, unknown]))
    expect_status(response, 207)
    results = creation_results(response)
    assert result_for(results, known).get('status') == [201], f'{response!r}: {known} has no 201 result'
    failed = [r for r in results if r['status'] == [404]]
    assert len(failed) == 1, f'{response!r}: expected one entry with api:hasHTTPStatus 404 for {unknown}'
    assert failed[0]['error'], f'{response!r}: the 404 entry has no api:hasError'


@requirement('LE-BULK-023')
def test_bulk_response_has_json_ld_content_type(node, bulk):
    targets = [publish(node, fixture('Piece.json')) for _ in range(2)]
    response = bulk(event(targets))
    expect_status(response, 207)
    expect_json_ld(response)


@requirement('LE-BULK-013')
def test_bulk_without_targets_is_invalid(node, bulk):
    body = event([])
    del body['cargo:eventFor']
    expect_status(bulk(body), 400)


@requirement('LE-BULK-008', 'LE-BULK-013')
def test_bulk_body_must_be_a_logistics_event(node, bulk):
    targets = [publish(node, fixture('Piece.json')) for _ in range(2)]
    body = fixture('Piece.json')
    body['cargo:eventFor'] = [{'@id': t} for t in targets]
    expect_status(bulk(body), 400)


@requirement('LE-BULK-011', 'LE-BULK-013')
def test_bulk_event_requires_an_event_date(node, bulk):
    targets = [publish(node, fixture('Piece.json')) for _ in range(2)]
    expect_status(bulk(event(targets, event_date=None)), 400)


@requirement('LE-BULK-014', 'LE-BULK-024')
def test_bulk_without_authentication_is_rejected(node, bulk):
    targets = [node.config.url(f'/logistics-objects/{uuid.uuid4()}') for _ in range(2)]
    expect_status(bulk(event(targets), authenticated=False), 401)


@requirement('LE-BULK-015')
def test_bulk_with_an_unsupported_content_type_is_rejected(node):
    response = node.post('/logistics-events', content='DEP', headers={'Content-Type': 'text/plain'})
    if response.status in (404, 405, 501):
        pytest.skip(f'POST /logistics-events answered {response.status}: the optional multi-target endpoint is not offered')
    expect_status(response, 415)
