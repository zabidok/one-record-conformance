import uuid

import pytest

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status
from onerecord_conformance.flows import fixture, grant, publish
from test_access_control import need_other_organization
from test_logistics_events import event, listed


def bulk(client, objects: list[str]):
    response = client.post('/logistics-events', json_body=event(objects))
    if response.status in (404, 405) and client.get(objects[0]).status != 404:
        pytest.skip(f'the node has no bulk endpoint ({response.status}), which it may')
    return response


@requirement('LE-BULK-001')
def test_one_event_for_several_objects(node, logistics_object):
    second = publish(node, fixture('Piece.json'))
    expect_status(bulk(node, [logistics_object, second]), 207)
    for uri in (logistics_object, second):
        items, _ = listed(node, uri)
        assert len(items) == 1, f'{uri}: the bulk request left the events {items}'


@requirement('LE-BULK-025', 'LE-BULK-026')
def test_bulk_events_are_created_only_where_permitted(node, other_node, node_config, logistics_object):
    organization = need_other_organization(node_config)
    forbidden = publish(node, fixture('Piece.json'))
    unknown = node.config.url(f'/logistics-objects/{uuid.uuid4()}')
    grant(node, logistics_object, organization, ['POST_LOGISTICS_EVENT'])
    expect_status(bulk(other_node, [logistics_object, forbidden, unknown]), 207)
    permitted, _ = listed(node, logistics_object)
    refused, _ = listed(node, forbidden)
    assert len(permitted) == 1, f'{logistics_object}: the permitted object has the events {permitted}'
    assert not refused, f'{forbidden}: an event was created without the permission: {refused}'
