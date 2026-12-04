import time
import uuid

import pytest
from rdflib import URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_http_date, expect_json_ld, expect_status
from onerecord_conformance.flows import (
    ACCEPTED,
    PENDING,
    REVOKED,
    decide,
    graph,
    latest_revision,
    request_status,
    set_goods_description,
    wait_for_status,
)
from onerecord_conformance.jsonld import API

UNSUPPORTED_MEDIA_TYPE = 'application/x-conformance-unsupported'


def create_change_request(node, lo_uri: str) -> str:
    body = set_goods_description(lo_uri, latest_revision(node, lo_uri), 'conformance: action request')
    response = node.patch(lo_uri, json_body=body)
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(f'could not request a change to set up the test: PATCH answered {response.status}', pytrace=False)
    return location


@pytest.fixture
def action_request(node, logistics_object) -> str:
    """A ChangeRequest of the holder, whatever its status."""
    return create_change_request(node, logistics_object)


@pytest.fixture
def pending_request(node, requester, logistics_object) -> str:
    """A ChangeRequest of the second organization, still in REQUEST_PENDING."""
    uri = create_change_request(requester, logistics_object)
    status = request_status(node, uri)
    if status != PENDING:
        pytest.fail(f'{uri}: a change request of an organization that is not the holder is {status}, not pending',
                    pytrace=False)
    return uri


@pytest.fixture
def holder_pending_request(node, logistics_object) -> str:
    """A ChangeRequest of the holder still in REQUEST_PENDING; skips when the holder's requests are decided at once."""
    uri = create_change_request(node, logistics_object)
    if request_status(node, uri) != PENDING:
        pytest.skip('the holder\'s change requests are accepted directly; with two organizations the request of '
                    'the second may be revoked by both, so no organization is left to be refused')
    return uri


def status_details(node, uri: str):
    response = node.get(uri)
    expect_status(response, 200)
    data = graph(response)
    subject = URIRef(uri)
    since = [str(v) for v in data.objects(subject, API.hasRequestStatusSince)]
    history = []
    for entry in data.objects(subject, API.hasRequestStatusHistory):
        history.append((
            [str(v) for v in data.objects(entry, API.hasRequestStatus)],
            [str(v) for v in data.objects(entry, API.hasRequestStatusSince)],
        ))
    return response, data, since, history


def accept(node, uri: str) -> None:
    expect_status(decide(node, uri, ACCEPTED), 204)
    assert wait_for_status(node, uri, lambda s: s != PENDING) == ACCEPTED, f'{uri} was not accepted'


# Get


@requirement('AR-009', 'AR-GET-002', 'AR-GET-007')
def test_action_request_is_accessible(node, action_request):
    expect_status(node.get(action_request), 200)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('AR-GET-003')),
    pytest.param('content-language', marks=requirement('AR-GET-004')),
    pytest.param('type', marks=requirement('AR-GET-005')),
    pytest.param('last-modified', marks=requirement('AR-GET-006')),
])
def test_action_request_has_header(node, action_request, check):
    response = node.get(action_request)
    expect_status(response, 200)
    if check == 'content-type':
        expect_json_ld(response)
    elif check == 'content-language':
        expect_header(response, 'Content-Language')
    elif check == 'type':
        assert expect_header(response, 'Type') == str(API.ChangeRequest), f'{response!r}: Type is {response.headers.get("Type")!r}'
    else:
        expect_http_date(response, 'Last-Modified')


@requirement('AR-GET-010')
def test_action_request_without_authentication_is_rejected(node, action_request):
    expect_status(node.get(action_request, authenticated=False), 401)


@requirement('AR-GET-011')
def test_action_request_for_another_organization_is_forbidden(other_node, action_request):
    expect_status(other_node.get(action_request), 403)


@requirement('AR-GET-013')
def test_action_request_with_an_unsupported_media_type_is_rejected(node, action_request):
    expect_status(node.get(action_request, headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)


# Status


@requirement('AR-002')
def test_status_represents_the_current_status(node, pending_request):
    assert request_status(node, pending_request) == PENDING
    accept(node, pending_request)
    assert request_status(node, pending_request) == ACCEPTED


@requirement('AR-003', 'AR-023')
def test_status_since_moves_with_the_status(node, pending_request):
    _, _, before, _ = status_details(node, pending_request)
    assert len(before) == 1, f'{pending_request}: api:hasRequestStatusSince is {before}, expected one value'
    time.sleep(1.1)
    accept(node, pending_request)
    _, _, after, _ = status_details(node, pending_request)
    assert len(after) == 1 and after != before, (
        f'{pending_request}: api:hasRequestStatusSince stayed {before} after the status changed'
    )


@requirement('AR-005')
def test_history_does_not_contain_the_current_status(node, pending_request):
    accept(node, pending_request)
    response, _, since, history = status_details(node, pending_request)
    current = [entry for entry in history if entry == ([ACCEPTED], since)]
    assert not current, f'{response!r}: api:hasRequestStatusHistory contains the current status {ACCEPTED} since {since}'


@requirement('AR-006', 'AR-024')
def test_history_keeps_the_previous_status(node, pending_request):
    _, _, pending_since, _ = status_details(node, pending_request)
    accept(node, pending_request)
    response, _, _, history = status_details(node, pending_request)
    assert ([PENDING], pending_since) in history, (
        f'{response!r}: api:hasRequestStatusHistory {history} has no entry {PENDING} since {pending_since}'
    )


@requirement('AR-012')
def test_holder_request_is_accepted_directly(node, action_request):
    status = wait_for_status(node, action_request, lambda s: s != PENDING, attempts=5)
    assert status == ACCEPTED, f'{action_request}: the holder\'s own change request is {status}'


# Update


@pytest.mark.parametrize('value', [ACCEPTED, 'REQUEST_ACCEPTED'])
@requirement('AR-PATCH-001', 'AR-PATCH-007')
def test_update_accepts_the_request(node, pending_request, value):
    expect_status(decide(node, pending_request, value), 204)
    assert wait_for_status(node, pending_request, lambda s: s != PENDING) == ACCEPTED


@requirement('AR-PATCH-008')
def test_update_with_an_invalid_status_is_rejected(node, pending_request):
    expect_status(decide(node, pending_request, 'REQUEST_CONFORMANCE_INVALID'), 400)


@requirement('AR-PATCH-009')
def test_update_without_authentication_is_rejected(node, pending_request):
    response = node.patch(pending_request, params={'status': ACCEPTED}, headers={'Content-Type': node.json_ld},
                          authenticated=False)
    expect_status(response, 401)


@requirement('AR-PATCH-010', 'AR-010')
def test_update_by_another_organization_is_forbidden(requester, node, pending_request):
    expect_status(decide(requester, pending_request, ACCEPTED), 403)
    assert request_status(node, pending_request) == PENDING


@requirement('AR-PATCH-012')
def test_update_with_an_unsupported_content_type_is_rejected(node, pending_request):
    response = node.patch(pending_request, params={'status': ACCEPTED}, headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


# Revoke


@requirement('AR-DELETE-001', 'AR-DELETE-002', 'AR-025')
def test_revoke_sets_revoked(node, requester, pending_request):
    expect_status(requester.delete(pending_request), 204)
    response, data, _, _ = status_details(node, pending_request)
    assert request_status(node, pending_request) == REVOKED
    assert list(data.objects(URIRef(pending_request), API.isRevokedAt)), f'{response!r}: api:isRevokedAt is missing'


@requirement('AR-DELETE-003')
def test_revoke_without_authentication_is_rejected(node, pending_request):
    expect_status(node.delete(pending_request, authenticated=False), 401)


@requirement('AR-DELETE-004', 'AR-001')
def test_revoke_by_another_organization_is_forbidden(other_node, node, holder_pending_request):
    expect_status(other_node.delete(holder_pending_request), 403)
    assert request_status(node, holder_pending_request) == PENDING


@requirement('AR-DELETE-006', 'AR-013')
def test_revoke_of_a_decided_change_request_is_refused(node, action_request):
    if request_status(node, action_request) == PENDING:
        accept(node, action_request)
    expect_status(node.delete(action_request), 422)
    assert request_status(node, action_request) == ACCEPTED


# Metadata


@requirement('AR-HEAD-003', 'AR-HEAD-008')
def test_head_of_an_action_request_succeeds(node, action_request):
    expect_status(node.head(action_request), 200)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('AR-HEAD-004')),
    pytest.param('content-language', marks=requirement('AR-HEAD-005')),
    pytest.param('type', marks=requirement('AR-HEAD-006')),
    pytest.param('last-modified', marks=requirement('AR-HEAD-007')),
])
def test_head_of_an_action_request_has_header(node, action_request, check):
    response = node.head(action_request)
    expect_status(response, 200)
    if check == 'content-type':
        expect_json_ld(response)
    elif check == 'content-language':
        expect_header(response, 'Content-Language')
    elif check == 'type':
        assert expect_header(response, 'Type') == str(API.ChangeRequest), f'{response!r}: Type is {response.headers.get("Type")!r}'
    else:
        expect_http_date(response, 'Last-Modified')


@requirement('AR-HEAD-001')
def test_update_moves_last_modified(node, pending_request):
    before = node.head(pending_request)
    expect_status(before, 200)
    time.sleep(1.1)
    accept(node, pending_request)
    after = node.head(pending_request)
    expect_status(after, 200)
    assert after.headers.get('Last-Modified') != before.headers.get('Last-Modified'), (
        f'{after!r}: Last-Modified stayed {after.headers.get("Last-Modified")!r} after the status changed'
    )


@requirement('AR-HEAD-011')
def test_head_of_an_action_request_without_authentication_is_rejected(node, action_request):
    expect_status(node.head(action_request, authenticated=False), 401)


@requirement('AR-HEAD-012')
def test_head_of_an_action_request_for_another_organization_is_forbidden(other_node, action_request):
    expect_status(other_node.head(action_request), 403)


@requirement('AR-HEAD-013')
def test_head_of_an_unknown_action_request_is_not_found(node):
    expect_status(node.head(f'/action-requests/{uuid.uuid4()}'), 404)


@requirement('AR-HEAD-014')
def test_head_of_an_action_request_with_an_unsupported_media_type_is_rejected(node, action_request):
    expect_status(node.head(action_request, headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)
