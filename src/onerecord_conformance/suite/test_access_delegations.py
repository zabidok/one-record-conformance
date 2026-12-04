
from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_status
from onerecord_conformance.jsonld import API

PARTNER = 'https://partner.conformance.invalid/logistics-objects/0f3c2b1a-9e8d-4c7b-a6f5-e4d3c2b1a0f9'


def delegation(lo_uri: str, requested_for: str = PARTNER) -> dict:
    return {
        '@context': {'api': str(API)},
        '@type': 'api:AccessDelegation',
        'api:hasDescription': 'conformance test delegation',
        'api:hasPermission': [{'@id': 'api:GET_LOGISTICS_OBJECT'}],
        'api:isRequestedFor': [{'@id': requested_for}],
        'api:notifyRequestStatusChange': False,
        'api:hasLogisticsObject': [{'@id': lo_uri}],
    }


@requirement('AD-006')
def test_delegation_request_is_created(node, logistics_object):
    expect_status(node.post('/access-delegations', json_body=delegation(logistics_object)), 201)


@requirement('AD-004', 'AD-002')
def test_delegation_request_location_is_readable_by_the_requestor(node, logistics_object):
    response = node.post('/access-delegations', json_body=delegation(logistics_object))
    expect_status(response, 201)
    expect_status(node.get(expect_header(response, 'Location')), 200)


@requirement('AD-005')
def test_delegation_request_type_is_returned(node, logistics_object):
    response = node.post('/access-delegations', json_body=delegation(logistics_object))
    expect_status(response, 201)
    expected = str(API.AccessDelegationRequest)
    assert expect_header(response, 'Type') == expected, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {expected}'


@requirement('AD-007')
def test_delegation_without_logistics_objects_is_invalid(node, logistics_object):
    body = delegation(logistics_object)
    del body['api:hasLogisticsObject']
    expect_status(node.post('/access-delegations', json_body=body), 400)


@requirement('AD-008')
def test_delegation_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.post('/access-delegations', json_body=delegation(logistics_object), authenticated=False), 401)


@requirement('AD-009')
def test_delegation_requested_by_an_organization_without_access_is_forbidden(other_node, logistics_object):
    expect_status(other_node.post('/access-delegations', json_body=delegation(logistics_object)), 403)


@requirement('AD-010')
def test_delegation_with_an_unsupported_content_type_is_rejected(node, logistics_object):
    response = node.post('/access-delegations', content='GET_LOGISTICS_OBJECT', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)
