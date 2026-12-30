import pytest

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status
from onerecord_conformance.flows import (
    ACCEPTED,
    PENDING,
    decide,
    fixture,
    grant,
    latest_revision,
    publish,
    set_goods_description,
    wait_for_status,
)
from onerecord_conformance.jsonld import API, server_information_values
from test_logistics_events import event, post_event


def need_other_organization(node_config) -> str:
    if node_config.other_organization is None:
        pytest.skip('needs other_organization in the node configuration: the organization other_auth acts for')
    return node_config.other_organization


@requirement('LE-CREATE-006')
def test_create_event_without_the_permission_is_forbidden(other_node, logistics_object):
    response = other_node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object))
    expect_status(response, 403)


@requirement('SEC-ACL-001')
def test_access_is_controlled_per_logistics_object(node, other_node, node_config, logistics_object):
    organization = need_other_organization(node_config)
    untouched = publish(node, fixture('Piece.json'))
    grant(node, logistics_object, organization, ['GET_LOGISTICS_OBJECT'])
    expect_status(other_node.get(logistics_object), 200)
    expect_status(other_node.get(untouched), 403)


@pytest.mark.parametrize('permission', [
    'GET_LOGISTICS_OBJECT', 'PATCH_LOGISTICS_OBJECT', 'POST_LOGISTICS_EVENT', 'GET_LOGISTICS_EVENT',
])
@requirement('SEC-ACL-002')
def test_permission_is_supported(node, other_node, node_config, logistics_object, permission):
    organization = need_other_organization(node_config)
    event_uri = post_event(node, logistics_object) if permission == 'GET_LOGISTICS_EVENT' else None
    # Whether a change request needs any permission is disputed (LO-PATCH-022), so it has no such control.
    if permission == 'GET_LOGISTICS_OBJECT':
        expect_status(other_node.get(logistics_object), 403)
    elif permission == 'POST_LOGISTICS_EVENT':
        expect_status(other_node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object)), 403)
    elif permission == 'GET_LOGISTICS_EVENT':
        expect_status(other_node.get(event_uri), 403)
    grant(node, logistics_object, organization, [permission])
    if permission == 'GET_LOGISTICS_OBJECT':
        expect_status(other_node.get(logistics_object), 200)
    elif permission == 'PATCH_LOGISTICS_OBJECT':
        revision = latest_revision(node, logistics_object)
        body = set_goods_description(logistics_object, revision, 'conformance: delegated change')
        expect_status(other_node.patch(logistics_object, json_body=body), 201)
    elif permission == 'POST_LOGISTICS_EVENT':
        expect_status(other_node.post(f'{logistics_object}/logistics-events', json_body=event(logistics_object)), 201)
    else:
        expect_status(other_node.get(event_uri), 200)


@requirement('SEC-ACL-007')
def test_single_and_public_authorization(request, node, other_node, node_config, server_information, logistics_object):
    organization = need_other_organization(node_config)
    expect_status(other_node.get(logistics_object), 403)
    grant(node, logistics_object, organization, ['GET_LOGISTICS_OBJECT'])
    expect_status(other_node.get(logistics_object), 200)
    # Public: an organization nobody granted anything reads a resource.
    third_node = request.getfixturevalue('third_node')
    expect_status(third_node.get(logistics_object), 403)
    holders = server_information_values(server_information, API.hasDataHolder)
    if not holders or third_node.get(holders[0]).status != 200:
        pytest.skip('single authorization works; public authorization cannot be shown, the API has no way to set it '
                    'and the data holder object of this node is not readable by every authenticated client')


@requirement('AD-TRUST-001')
def test_revoking_the_second_party_revokes_the_third(node, other_node, third_node, node_config, logistics_object):
    second = need_other_organization(node_config)
    second_grant = grant(node, logistics_object, second, ['GET_LOGISTICS_OBJECT'])
    body = {
        '@context': {'api': str(API)},
        '@type': 'api:AccessDelegation',
        'api:hasDescription': 'conformance: the second organization passes its access on',
        'api:hasPermission': [{'@id': 'api:GET_LOGISTICS_OBJECT'}],
        'api:isRequestedFor': [{'@id': node_config.third_organization}],
        'api:notifyRequestStatusChange': False,
        'api:hasLogisticsObject': [{'@id': logistics_object}],
    }
    response = other_node.post('/access-delegations', json_body=body)
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.skip(f'the node does not let the second party delegate further: POST /access-delegations answered {response.status}')
    if wait_for_status(node, location, lambda s: s != PENDING, attempts=3) == PENDING:
        decide(node, location, ACCEPTED)
    if wait_for_status(node, location, lambda s: s != PENDING) != ACCEPTED:
        pytest.skip('the delegation to the third organization was not accepted')
    expect_status(third_node.get(logistics_object), 200)
    expect_status(node.delete(second_grant), 204)
    expect_status(other_node.get(logistics_object), 403)
    expect_status(third_node.get(logistics_object), 403)
