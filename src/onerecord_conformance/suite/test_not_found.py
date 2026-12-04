import uuid

import pytest

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_json_ld, expect_status


def unknown_id() -> str:
    return str(uuid.uuid4())


@requirement('LO-GET-026')
def test_unknown_logistics_object_is_not_found(node):
    expect_status(node.get(f'/logistics-objects/{unknown_id()}'), 404)


@requirement('LO-AUDIT-014')
def test_audit_trail_of_an_unknown_logistics_object_is_not_found(node):
    expect_status(node.get(f'/logistics-objects/{unknown_id()}/audit-trail'), 404)


@requirement('LE-LIST-022')
def test_events_of_an_unknown_logistics_object_are_not_found(node):
    expect_status(node.get(f'/logistics-objects/{unknown_id()}/logistics-events'), 404)


@requirement('AR-GET-012')
def test_unknown_action_request_is_not_found(node):
    expect_status(node.get(f'/action-requests/{unknown_id()}'), 404)


@requirement('AR-DELETE-005')
def test_revoking_an_unknown_action_request_is_not_found(node):
    expect_status(node.delete(f'/action-requests/{unknown_id()}'), 404)


@requirement('AR-PATCH-011')
def test_updating_an_unknown_action_request_is_not_found(node):
    response = node.patch(f'/action-requests/{unknown_id()}', params={'status': 'REQUEST_ACCEPTED'}, json_body={})
    expect_status(response, 404)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('AR-PATCH-005')),
    pytest.param('content-language', marks=requirement('AR-PATCH-006')),
])
def test_action_request_update_error_has_headers(node, check):
    response = node.patch(f'/action-requests/{unknown_id()}', params={'status': 'REQUEST_ACCEPTED'}, json_body={})
    assert response.status >= 400, f'{response!r}: expected an error response to inspect'
    if check == 'content-type':
        expect_json_ld(response)
    else:
        expect_header(response, 'Content-Language')
