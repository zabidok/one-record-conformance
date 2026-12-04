import time
from datetime import datetime, timezone

import pytest
from rdflib import RDF, URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_http_date, expect_json_ld, expect_status
from onerecord_conformance.flows import (
    ACCEPTED,
    FAILED,
    PENDING,
    REJECTED,
    apply_change,
    change,
    decide,
    fixture,
    graph,
    latest_revision,
    operation,
    publish,
    request_status,
    set_goods_description,
    utc_stamp,
    wait_for_status,
)
from onerecord_conformance.jsonld import API, CARGO

PIECE = str(CARGO.Piece)
UNSUPPORTED_MEDIA_TYPE = 'application/x-conformance-unsupported'


def shipment_with_pieces(*piece_uris: str) -> dict:
    return {
        '@context': {'cargo': str(CARGO)},
        '@type': 'cargo:Shipment',
        'cargo:goodsDescription': 'conformance test shipment',
        'cargo:pieces': [{'@id': uri} for uri in piece_uris],
    }


def goods_descriptions(node, uri: str, **params) -> list[str]:
    response = node.get(uri, params=params or None)
    expect_status(response, 200)
    return [str(v) for v in graph(response).objects(URIRef(uri), CARGO.goodsDescription)]


def rejected_or_refused(node, response) -> str:
    """A requested change counts as rejected when the PATCH is refused, or its ChangeRequest ends rejected or failed."""
    if 400 <= response.status < 500:
        return f'refused with {response.status}'
    location = response.headers.get('location')
    assert response.status == 201 and location, f'{response!r}: expected the change to be refused or rejected'
    status = wait_for_status(node, location, lambda s: s != PENDING, attempts=3)
    if status == PENDING:
        decide(node, location, ACCEPTED)
        status = wait_for_status(node, location, lambda s: s != PENDING)
    assert status in (REJECTED, FAILED), f'{location}: the change request ended as {status}, expected it rejected or failed'
    return status


# Create


@requirement('LO-CREATE-003', 'LO-CREATE-005')
def test_create_returns_201_with_location(node):
    response = node.post('/logistics-objects', json_body=fixture('Piece.json'))
    expect_status(response, 201)
    expect_header(response, 'Location')


@requirement('LO-CREATE-004')
def test_create_returns_the_type(node):
    response = node.post('/logistics-objects', json_body=fixture('Piece.json'))
    expect_status(response, 201)
    assert expect_header(response, 'Type') == PIECE, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {PIECE}'


@requirement('LO-CREATE-001', 'LO-CREATE-006')
def test_create_rejects_a_class_that_is_not_a_logistics_object(node):
    body = {'@context': {'cargo': str(CARGO)}, '@type': 'cargo:Value', 'cargo:unit': 'KGM', 'cargo:numericalValue': 1.0}
    expect_status(node.post('/logistics-objects', json_body=body), 400)


@requirement('LO-CREATE-006')
def test_create_rejects_a_body_that_is_not_json_ld(node):
    response = node.post('/logistics-objects', content='{"@type": ', headers={'Content-Type': node.json_ld})
    expect_status(response, 400)


@requirement('LO-CREATE-007')
def test_create_without_authentication_is_rejected(node):
    expect_status(node.post('/logistics-objects', json_body=fixture('Piece.json'), authenticated=False), 401)


@requirement('LO-CREATE-008')
def test_create_by_another_organization_is_forbidden(other_node):
    expect_status(other_node.post('/logistics-objects', json_body=fixture('Piece.json')), 403)


@requirement('LO-CREATE-009')
def test_create_with_an_existing_id_conflicts(node, logistics_object):
    body = fixture('Piece.json')
    body['@id'] = logistics_object
    expect_status(node.post('/logistics-objects', json_body=body), 409)


@requirement('LO-CREATE-010')
def test_create_with_an_unsupported_content_type_is_rejected(node):
    response = node.post('/logistics-objects', content='cargo:Piece', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


# Get


@requirement('LO-GET-001', 'LO-GET-002', 'LO-GET-012', 'LO-GET-021')
def test_get_returns_the_logistics_object(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    types = set(graph(response).objects(URIRef(logistics_object), RDF.type))
    assert CARGO.Piece in types, f'{response!r}: the body has no node {logistics_object} of type cargo:Piece'


@pytest.mark.parametrize('header', [
    pytest.param('Content-Language', marks=requirement('LO-GET-014')),
    pytest.param('Type', marks=requirement('LO-GET-015')),
    pytest.param('Revision', marks=requirement('LO-GET-016')),
    pytest.param('Latest-Revision', marks=requirement('LO-GET-017')),
])
def test_get_has_header(node, logistics_object, header):
    response = node.get(logistics_object)
    expect_status(response, 200)
    expect_header(response, header)


@requirement('LO-GET-015')
def test_get_type_header_names_the_type(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    assert expect_header(response, 'Type') == PIECE, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {PIECE}'


@requirement('LO-GET-018')
def test_get_has_last_modified(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    expect_http_date(response, 'Last-Modified')


@requirement('LO-GET-019')
def test_get_body_carries_the_revisions(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    data = graph(response)
    for predicate in (API.hasRevision, API.hasLatestRevision):
        assert list(data.objects(URIRef(logistics_object), predicate)), (
            f'{response!r}: the logistics object has no {predicate}'
        )


@requirement('LO-GET-003', 'LO-PATCH-013')
def test_get_returns_the_latest_version(node, logistics_object):
    before = latest_revision(node, logistics_object)
    apply_change(node, logistics_object, set_goods_description(logistics_object, before, 'conformance: latest'))
    response = node.get(logistics_object)
    expect_status(response, 200)
    assert 'conformance: latest' in goods_descriptions(node, logistics_object)
    assert response.headers.get('Latest-Revision') == str(before + 1), (
        f'{response!r}: Latest-Revision is {response.headers.get("Latest-Revision")!r} after one applied change '
        f'to revision {before}, expected {before + 1}'
    )


@requirement('LO-GET-004', 'LO-GET-005', 'LO-GET-009')
def test_embedded_replaces_linked_objects(node, logistics_object):
    shipment = publish(node, shipment_with_pieces(logistics_object))
    response = node.get(shipment, params={'embedded': 'true'})
    expect_status(response, 200)
    types = set(graph(response).objects(URIRef(logistics_object), RDF.type))
    assert CARGO.Piece in types, f'{response!r}: with embedded=true the linked Piece {logistics_object} is not embedded'


@requirement('LO-GET-020')
def test_embedded_objects_carry_their_revisions(node, logistics_object):
    shipment = publish(node, shipment_with_pieces(logistics_object))
    response = node.get(shipment, params={'embedded': 'true'})
    expect_status(response, 200)
    data = graph(response)
    for predicate in (API.hasRevision, API.hasLatestRevision):
        assert list(data.objects(URIRef(logistics_object), predicate)), (
            f'{response!r}: the embedded Piece {logistics_object} has no {predicate}'
        )


@requirement('LO-GET-006')
def test_embedded_does_not_resolve_objects_of_other_servers(node):
    foreign = 'https://conformance.invalid/logistics-objects/7a1f0c9e-1d55-4c3e-9b1a-9c0a2f6d8e11'
    shipment = publish(node, shipment_with_pieces(foreign))
    response = node.get(shipment, params={'embedded': 'true'})
    expect_status(response, 200)
    data = graph(response)
    assert (URIRef(shipment), CARGO.pieces, URIRef(foreign)) in data, f'{response!r}: the link to {foreign} is gone'
    resolved = [(p, o) for p, o in data.predicate_objects(URIRef(foreign)) if p != RDF.type]
    assert not resolved, f'{response!r}: the server put data about {foreign}, an object of another server: {resolved}'


@requirement('LO-GET-010', 'LO-HIST-001', 'LO-HIST-002')
def test_at_returns_the_historical_version(node, logistics_object):
    time.sleep(1.1)
    moment = utc_stamp(datetime.now(timezone.utc))
    time.sleep(1.1)
    revision = latest_revision(node, logistics_object)
    apply_change(node, logistics_object, set_goods_description(logistics_object, revision, 'conformance: later'))
    response = node.get(logistics_object, params={'at': moment})
    expect_status(response, 200)
    assert response.headers.get('Revision') == str(revision), (
        f'{response!r}: Revision is {response.headers.get("Revision")!r} at {moment}, expected {revision}'
    )
    assert 'conformance: later' not in goods_descriptions(node, logistics_object, at=moment), (
        f'{response!r}: the version at {moment} already contains a change made after it'
    )


@requirement('LO-GET-024')
def test_get_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.get(logistics_object, authenticated=False), 401)


@requirement('LO-GET-025')
def test_get_by_another_organization_is_forbidden(other_node, logistics_object):
    expect_status(other_node.get(logistics_object), 403)


@requirement('LO-GET-027')
def test_get_with_an_unsupported_media_type_is_rejected(node, logistics_object):
    expect_status(node.get(logistics_object, headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)


@requirement('LO-HEAD-013')
def test_head_by_another_organization_is_forbidden(other_node, logistics_object):
    expect_status(other_node.head(logistics_object), 403)


@requirement('LO-HEAD-015')
def test_head_with_an_unsupported_media_type_is_rejected(node, logistics_object):
    expect_status(node.head(logistics_object, headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)


# Update


@requirement('LO-PATCH-019')
def test_change_request_is_created(node, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: created')
    expect_status(node.patch(logistics_object, json_body=body), 201)


@requirement('LO-PATCH-015')
def test_change_request_location_is_returned(node, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: location')
    response = node.patch(logistics_object, json_body=body)
    expect_status(response, 201)
    expect_header(response, 'Location')


@requirement('LO-PATCH-016')
def test_change_request_type_is_returned(node, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: type')
    response = node.patch(logistics_object, json_body=body)
    expect_status(response, 201)
    assert expect_header(response, 'Type') == str(API.ChangeRequest)


@requirement('LO-PATCH-002')
def test_requester_can_read_its_change_request(node, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: readable')
    response = node.patch(logistics_object, json_body=body)
    expect_status(response, 201)
    expect_status(node.get(expect_header(response, 'Location')), 200)


@requirement('LO-PATCH-020')
def test_change_without_operations_is_invalid(node, logistics_object):
    body = change(logistics_object, latest_revision(node, logistics_object), [])
    del body['api:hasOperation']
    expect_status(node.patch(logistics_object, json_body=body), 400)


@requirement('LO-PATCH-011')
def test_change_for_another_logistics_object_is_refused(node, logistics_object):
    other = publish(node, fixture('Piece.json'))
    body = set_goods_description(other, latest_revision(node, logistics_object), 'conformance: mismatch')
    expect_status(node.patch(logistics_object, json_body=body), 400)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('LO-PATCH-017')),
    pytest.param('content-language', marks=requirement('LO-PATCH-018')),
])
def test_refused_change_has_error_headers(node, logistics_object, check):
    other = publish(node, fixture('Piece.json'))
    body = set_goods_description(other, latest_revision(node, logistics_object), 'conformance: mismatch')
    response = node.patch(logistics_object, json_body=body)
    assert response.status >= 400, f'{response!r}: expected an error response to inspect'
    if check == 'content-type':
        expect_json_ld(response)
    else:
        expect_header(response, 'Content-Language')


@requirement('LO-PATCH-009', 'LO-PATCH-010')
def test_change_of_events_is_rejected(node, logistics_object):
    event = f'{logistics_object}/logistics-events/2b7d6f0a-8c1e-4f5a-9d3b-6e2c1a0f9b47'
    body = change(logistics_object, latest_revision(node, logistics_object), [
        operation('ADD', logistics_object, CARGO.events, str(CARGO.LogisticsEvent), event),
    ])
    rejected_or_refused(node, node.patch(logistics_object, json_body=body))


@requirement('LO-PATCH-008')
def test_change_cannot_create_another_logistics_object(node, logistics_object):
    created = node.config.url('/logistics-objects/5d0e3c2a-6f41-4b8e-a7c9-0b1d2e3f4a5b')
    body = change(logistics_object, latest_revision(node, logistics_object), [
        operation('ADD', created, CARGO.goodsDescription, 'http://www.w3.org/2001/XMLSchema#string', 'created by PATCH'),
    ])
    rejected_or_refused(node, node.patch(logistics_object, json_body=body))
    expect_status(node.get(created), 404)


@requirement('LO-PATCH-003', 'LO-PATCH-004')
def test_a_failing_operation_fails_the_whole_change(node, logistics_object):
    revision = latest_revision(node, logistics_object)
    body = change(logistics_object, revision, [
        operation('ADD', logistics_object, CARGO.goodsDescription, 'http://www.w3.org/2001/XMLSchema#string',
                  'conformance: must not be applied'),
        operation('ADD', logistics_object, CARGO.coload, 'http://www.w3.org/2001/XMLSchema#boolean', 'not a boolean'),
    ])
    rejected_or_refused(node, node.patch(logistics_object, json_body=body))
    assert 'conformance: must not be applied' not in goods_descriptions(node, logistics_object), (
        'an operation of a failed change was applied'
    )
    assert latest_revision(node, logistics_object) == revision, 'the revision changed although the change failed'


@requirement('LO-PATCH-005')
def test_failed_change_request_documents_the_error(node, requester, logistics_object):
    body = change(logistics_object, latest_revision(node, logistics_object), [
        operation('ADD', logistics_object, CARGO.coload, 'http://www.w3.org/2001/XMLSchema#boolean', 'not a boolean'),
    ])
    response = requester.patch(logistics_object, json_body=body)
    if response.status != 201:
        pytest.skip(f'the server refused the change with {response.status}; there is no ChangeRequest to inspect')
    location = expect_header(response, 'Location')
    rejected_or_refused(node, response)
    details = node.get(location)
    expect_status(details, 200)
    errors = list(graph(details).objects(URIRef(location), API.hasError))
    assert errors, f'{details!r}: the failed ChangeRequest has no api:hasError'


@requirement('LO-PATCH-007')
def test_accepting_one_change_rejects_others_on_the_same_revision(node, requester, logistics_object):
    revision = latest_revision(node, logistics_object)
    first = requester.patch(logistics_object, json_body=set_goods_description(logistics_object, revision, 'conformance: first'))
    second = requester.patch(logistics_object, json_body=set_goods_description(logistics_object, revision, 'conformance: second'))
    expect_status(first, 201)
    expect_status(second, 201)
    first_uri, second_uri = first.headers['location'], second.headers['location']
    for uri in (first_uri, second_uri):
        assert request_status(node, uri) == PENDING, f'{uri}: a change request of an organization that is not the holder is not pending'
    expect_status(decide(node, first_uri, ACCEPTED), 204)
    status = wait_for_status(node, second_uri, lambda s: s != PENDING)
    assert status == REJECTED, f'{second_uri}: still {status} after another change of revision {revision} was accepted'


@requirement('LO-PATCH-012')
def test_embedded_object_added_by_a_change_gets_an_id(node, logistics_object):
    xsd = 'http://www.w3.org/2001/XMLSchema#'
    body = change(logistics_object, latest_revision(node, logistics_object), [
        operation('ADD', logistics_object, CARGO.grossWeight, str(CARGO.Value), '_:b0'),
        operation('ADD', '_:b0', CARGO.unit, 'https://onerecord.iata.org/ns/code-lists/MeasurementUnitCode',
                  'https://onerecord.iata.org/ns/code-lists/MeasurementUnitCode#KGM'),
        operation('ADD', '_:b0', CARGO.numericalValue, xsd + 'double', '20.0'),
    ])
    apply_change(node, logistics_object, body)
    response = node.get(logistics_object)
    expect_status(response, 200)
    weights = list(graph(response).objects(URIRef(logistics_object), CARGO.grossWeight))
    assert weights, f'{response!r}: grossWeight was not added'
    assert all(isinstance(w, URIRef) for w in weights), f'{response!r}: grossWeight has no generated id: {weights}'


@requirement('LO-PATCH-021')
def test_change_without_authentication_is_rejected(node, logistics_object):
    body = set_goods_description(logistics_object, 1, 'conformance: anonymous')
    expect_status(node.patch(logistics_object, json_body=body, authenticated=False), 401)


@requirement('LO-PATCH-022')
def test_change_by_an_organization_without_access_is_forbidden(other_node, logistics_object):
    body = set_goods_description(logistics_object, 1, 'conformance: other')
    expect_status(other_node.patch(logistics_object, json_body=body), 403)


@requirement('LO-PATCH-023')
def test_change_of_an_unknown_logistics_object_is_not_found(node):
    unknown = node.config.url('/logistics-objects/0b9f4c1e-3a2d-4e5f-8a7b-6c5d4e3f2a1b')
    expect_status(node.patch(unknown, json_body=set_goods_description(unknown, 1, 'conformance: unknown')), 404)


@requirement('LO-PATCH-024')
def test_change_with_an_unsupported_content_type_is_rejected(node, logistics_object):
    response = node.patch(logistics_object, content='goodsDescription=x', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


# Audit trail


@pytest.fixture
def changed_object(node, logistics_object):
    """A Piece with one applied change; returns (uri, change request uri, a stamp before the change)."""
    time.sleep(1.1)
    before = utc_stamp(datetime.now(timezone.utc))
    time.sleep(1.1)
    revision = latest_revision(node, logistics_object)
    request = apply_change(node, logistics_object, set_goods_description(logistics_object, revision, 'conformance: audited'))
    return logistics_object, request, before


def audited_requests(node, uri: str, **params) -> list[str]:
    response = node.get(f'{uri}/audit-trail', params=params or None)
    expect_status(response, 200)
    data = graph(response)
    trails = list(data.subjects(RDF.type, API.AuditTrail))
    assert trails, f'{response!r}: the body has no api:AuditTrail'
    return [str(r) for r in data.objects(trails[0], API.hasActionRequest)]


@requirement('LO-AUDIT-006', 'LO-AUDIT-009')
def test_audit_trail_is_returned(node, logistics_object):
    expect_status(node.get(f'{logistics_object}/audit-trail'), 200)


@requirement('LO-AUDIT-007')
def test_audit_trail_has_json_ld_content_type(node, logistics_object):
    response = node.get(f'{logistics_object}/audit-trail')
    expect_status(response, 200)
    expect_json_ld(response)


@requirement('LO-AUDIT-008')
def test_audit_trail_has_content_language(node, logistics_object):
    response = node.get(f'{logistics_object}/audit-trail')
    expect_status(response, 200)
    expect_header(response, 'Content-Language')


@requirement('LO-AUDIT-001')
def test_audit_trail_lists_the_decided_change_request(node, changed_object):
    uri, request, _ = changed_object
    assert request in audited_requests(node, uri), f'{request} is missing from the audit trail of {uri}'
    assert request_status(node, request) == ACCEPTED


@requirement('LO-AUDIT-002')
def test_audit_trail_updated_from_excludes_earlier_requests(node, changed_object):
    uri, request, _ = changed_object
    time.sleep(1.1)
    after = utc_stamp(datetime.now(timezone.utc))
    assert request not in audited_requests(node, uri, **{'updated-from': after}), (
        f'updated-from={after} still lists {request}, made before it'
    )


@requirement('LO-AUDIT-003')
def test_audit_trail_updated_to_excludes_later_requests(node, changed_object):
    uri, request, before = changed_object
    assert request not in audited_requests(node, uri, **{'updated-to': before}), (
        f'updated-to={before} still lists {request}, made after it'
    )


@requirement('LO-AUDIT-004')
def test_audit_trail_filters_by_status(node, changed_object):
    uri, request, _ = changed_object
    assert request in audited_requests(node, uri, status=ACCEPTED), f'status=REQUEST_ACCEPTED does not list {request}'
    assert request not in audited_requests(node, uri, status=REJECTED), f'status=REQUEST_REJECTED lists accepted {request}'


@requirement('LO-AUDIT-012')
def test_audit_trail_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.get(f'{logistics_object}/audit-trail', authenticated=False), 401)


@requirement('LO-AUDIT-013')
def test_audit_trail_for_another_organization_is_forbidden(other_node, logistics_object):
    expect_status(other_node.get(f'{logistics_object}/audit-trail'), 403)


@requirement('LO-AUDIT-015')
def test_audit_trail_with_an_unsupported_media_type_is_rejected(node, logistics_object):
    expect_status(node.get(f'{logistics_object}/audit-trail', headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)
