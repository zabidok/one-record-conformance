"""The node as a publisher: the suite subscribes the second organization and receives what the node sends it."""
import pytest
from rdflib import XSD

from onerecord_conformance import requirement
from onerecord_conformance.flows import (
    ACCEPTED,
    PENDING,
    apply_change,
    decide,
    grant,
    latest_revision,
    set_goods_description,
    wait_for_status,
)
from onerecord_conformance.jsonld import API
from test_logistics_events import post_event
from test_subscriptions import subscription

UPDATED = str(API.LOGISTICS_OBJECT_UPDATED)
EVENT_RECEIVED = str(API.LOGISTICS_EVENT_RECEIVED)


@pytest.fixture
def subscribe(node, other_node, node_config, receiver):
    """Subscribe the second organization and have the holder accept; revoked again after the test."""
    made = []

    def send(body: dict) -> None:
        response = other_node.post('/subscriptions', json_body=body)
        location = response.headers.get('location')
        if response.status != 201 or not location:
            pytest.skip(f'the node refused the subscription of the second organization ({response.status})')
        made.append(location)
        if wait_for_status(node, location, lambda s: s != PENDING, attempts=2) == PENDING:
            decide(node, location, ACCEPTED)
        if wait_for_status(node, location, lambda s: s != PENDING) != ACCEPTED:
            pytest.skip(f'the subscription {location} of the second organization was not accepted')

    yield send
    for location in made:
        node.delete(location)


@pytest.fixture
def subscribed_object(node, node_config, logistics_object, subscribe) -> str:
    grant(node, logistics_object, node_config.other_organization, ['GET_LOGISTICS_OBJECT'])
    body = subscription(node_config.other_organization, logistics_object)
    body['api:includeSubscriptionEventType'] = [{'@id': 'api:LOGISTICS_OBJECT_UPDATED'}, {'@id': 'api:LOGISTICS_EVENT_RECEIVED'}]
    subscribe(body)
    return logistics_object


def update(node, lo_uri: str) -> None:
    revision = latest_revision(node, lo_uri)
    apply_change(node, lo_uri, set_goods_description(lo_uri, revision, 'conformance: notify the subscriber'))


def expect_delivery(receiver, node_config, lo_uri: str, event_type: str, accepted: bool = True):
    delivery = receiver.wait_for(
        lambda d: d.accepted is accepted and d.is_about(lo_uri) and event_type in d.event_types,
        node_config.receiver.timeout,
    )
    assert delivery, (
        f'no {event_type.rsplit("#", 1)[-1]} notification about {lo_uri} reached the receiver in '
        f'{node_config.receiver.timeout:.0f} s; the subscriber is {node_config.other_organization}'
    )
    return delivery


@requirement('NOTIF-008')
def test_notification_request_has_the_required_headers(node, node_config, receiver, subscribed_object):
    update(node, subscribed_object)
    delivery = expect_delivery(receiver, node_config, subscribed_object, UPDATED)
    assert delivery.headers.get('accept'), f'the notification request has the headers {sorted(delivery.headers)}, not Accept'


@requirement('SUB-003', 'SUB-005', 'SUB-GET-005')
def test_a_notification_is_delivered_after_the_subscriber_was_unavailable(node, node_config, receiver, subscribed_object):
    receiver.refuse_for(node_config.receiver.outage)
    update(node, subscribed_object)
    def is_the_update(delivery) -> bool:
        return delivery.is_about(subscribed_object) and UPDATED in delivery.event_types

    delivery = receiver.wait_for(lambda d: d.accepted and is_the_update(d), node_config.receiver.timeout)
    refused = [d for d in receiver.deliveries if not d.accepted and is_the_update(d)]
    assert delivery, (
        f'the subscriber refused {len(refused)} attempts while unavailable for {node_config.receiver.outage:.0f} s '
        'and the notification never came again'
    )
    if not refused:
        pytest.skip(f'the node first sent the notification after the outage of {node_config.receiver.outage:.0f} s, '
                    'so no retry was seen; set a longer receiver.outage')


@requirement('NOTIF-019')
def test_only_an_event_notification_links_events(node, node_config, receiver, subscribed_object):
    update(node, subscribed_object)
    updated = expect_delivery(receiver, node_config, subscribed_object, UPDATED)
    assert not list(updated.graph.objects(None, API.hasLogisticsEvent)), 'an UPDATED notification links a logistics event'
    event = post_event(node, subscribed_object)
    received = expect_delivery(receiver, node_config, subscribed_object, EVENT_RECEIVED)
    linked = [str(v) for v in received.graph.objects(None, API.hasLogisticsEvent)]
    assert linked == [event], f'the LOGISTICS_EVENT_RECEIVED notification links {linked}, expected {event}'


@requirement('NOTIF-009')
def test_the_object_is_not_sent_to_a_subscriber_without_access(node, node_config, receiver, logistics_object, subscribe):
    """The subscription is made while the subscriber has access; the access is then withdrawn."""
    access = grant(node, logistics_object, node_config.other_organization, ['GET_LOGISTICS_OBJECT'])
    body = subscription(node_config.other_organization, logistics_object)
    body['api:sendLogisticsObjectBody'] = {'@type': str(XSD.boolean), '@value': 'true'}
    subscribe(body)
    revoked = node.delete(access)
    if revoked.status != 204:
        pytest.skip(f'the access could not be withdrawn to set up the test: DELETE answered {revoked.status}')
    secret = 'conformance: not for this subscriber'
    apply_change(node, logistics_object, set_goods_description(logistics_object, latest_revision(node, logistics_object), secret))
    delivery = receiver.wait_for(
        lambda d: d.is_about(logistics_object) and UPDATED in d.event_types, node_config.receiver.timeout / 3,
    )
    if not delivery:
        pytest.skip('the node sent the subscriber without access no notification of the change, '
                    'so there is no body to inspect')
    assert secret.encode() not in delivery.body, 'the notification carries the object the subscriber may not read'
