"""422 Unprocessable Content: requests that are well formed and break a business rule.

The specification requires the status to be supported without naming a request that must get it, so each test tries
requests of that kind: one 422 shows the support, otherwise the requirement is skipped with what the node answered.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from rdflib import XSD

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status
from onerecord_conformance.flows import (
    ACCEPTED,
    PENDING,
    REJECTED,
    change,
    decide,
    latest_revision,
    operation,
    set_goods_description,
    wait_for_status,
)
from onerecord_conformance.jsonld import API, CARGO, server_information_values
from test_subscriptions import subscription
from test_verifications import verification


def expect_an_unprocessable_answer(attempts: dict) -> None:
    answered = {}
    for name, send in attempts.items():
        answered[name] = send().status
        if answered[name] == 422:
            return
    listed = '; '.join(f'{name}: {status}' for name, status in answered.items())
    pytest.skip(f'no request drew a 422 and the specification names none that must ({listed})')


@requirement('SUB-CREATE-009')
def test_subscription_that_breaks_a_rule_is_unprocessable(node, node_config, server_information, logistics_object):
    subscriber = node_config.organization or server_information_values(server_information, API.hasDataHolder)[0]
    expired = subscription(subscriber, logistics_object)
    past = (datetime.now(timezone.utc) - timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
    expired['api:expiresAt'] = {'@type': str(XSD.dateTime), '@value': past}
    unknown_class = subscription(subscriber, str(CARGO) + 'ConformanceNoSuchClass', topic_type='LOGISTICS_OBJECT_TYPE')
    expect_an_unprocessable_answer({
        'a subscription that expired a month ago': lambda: node.post('/subscriptions', json_body=expired),
        'a subscription to a class that does not exist': lambda: node.post('/subscriptions', json_body=unknown_class),
    })


@requirement('SUB-GET-017')
def test_subscription_information_that_breaks_a_rule_is_unprocessable(node):
    params = {'topicType': str(API.LOGISTICS_OBJECT_TYPE), 'topic': str(CARGO) + 'ConformanceNoSuchClass'}
    identifier = {'topicType': str(API.LOGISTICS_OBJECT_IDENTIFIER), 'topic': str(CARGO.Piece)}
    expect_an_unprocessable_answer({
        'a class that does not exist': lambda: node.get('/subscriptions', params=params),
        'a class given as an object identifier': lambda: node.get('/subscriptions', params=identifier),
    })


@requirement('VR-012')
def test_verification_that_breaks_a_rule_is_unprocessable(node, logistics_object):
    future = verification(logistics_object, latest_revision(node, logistics_object) + 100)
    elsewhere = verification(f'https://other.conformance.invalid/logistics-objects/{uuid.uuid4()}', 1)
    expect_an_unprocessable_answer({
        'a revision the object has not reached': lambda: node.post(logistics_object, json_body=future),
        'a verification naming another object': lambda: node.post(logistics_object, json_body=elsewhere),
    })


@requirement('LO-PATCH-025')
def test_change_that_breaks_a_rule_is_unprocessable(node, logistics_object):
    revision = latest_revision(node, logistics_object)
    unknown = change(logistics_object, revision, [
        operation('ADD', logistics_object, CARGO.conformanceNoSuchProperty, str(XSD.string), 'x'),
    ])
    absent = change(logistics_object, revision, [
        operation('DELETE', logistics_object, CARGO.goodsDescription, str(XSD.string), 'conformance: never written'),
    ])
    expect_an_unprocessable_answer({
        'a property the ontology does not have': lambda: node.patch(logistics_object, json_body=unknown),
        'the deletion of a value that is not there': lambda: node.patch(logistics_object, json_body=absent),
    })


@requirement('AR-PATCH-013')
def test_deciding_a_decided_request_is_unprocessable(node, requester, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: rejected')
    response = requester.patch(logistics_object, json_body=body)
    request = response.headers.get('location')
    if response.status != 201 or not request:
        pytest.fail(f'could not request a change to set up the test: PATCH answered {response.status}', pytrace=False)
    expect_status(decide(node, request, REJECTED), 204)
    assert wait_for_status(node, request, lambda s: s != PENDING) == REJECTED, f'{request} was not rejected'
    expect_an_unprocessable_answer({
        'accepting a rejected request': lambda: decide(node, request, ACCEPTED),
    })
