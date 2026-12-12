import pytest
from rdflib import RDF

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_json_ld, expect_status
from onerecord_conformance.flows import graph
from onerecord_conformance.jsonld import API, CARGO, server_information_values

XSD_ANY_URI = 'http://www.w3.org/2001/XMLSchema#anyURI'


@pytest.fixture(scope='session')
def data_holder(server_information) -> str:
    holders = server_information_values(server_information, API.hasDataHolder)
    if len(holders) != 1:
        pytest.fail(f'api:hasDataHolder of the server information is {holders}; the test needs the data holder', pytrace=False)
    return holders[0]


@pytest.fixture(scope='session')
def subscriber(node_config, data_holder) -> str:
    # A client may subscribe only for the organization its token was issued for; without `organization` in the
    # configuration that is assumed to be the node's own data holder.
    return node_config.organization or data_holder


def subscription(subscriber: str, topic: str, topic_type: str = 'LOGISTICS_OBJECT_IDENTIFIER') -> dict:
    return {
        '@context': {'api': str(API)},
        '@type': 'api:Subscription',
        'api:hasContentType': 'application/ld+json',
        'api:hasSubscriber': {'@id': subscriber},
        'api:hasTopicType': {'@id': f'api:{topic_type}'},
        'api:includeSubscriptionEventType': [{'@id': 'api:LOGISTICS_OBJECT_UPDATED'}],
        'api:hasTopic': {'@type': XSD_ANY_URI, '@value': topic},
    }


# Subscribe


@requirement('SUB-CREATE-004', 'SUB-GET-001')
def test_subscription_to_an_existing_object_is_created(node, subscriber, logistics_object):
    expect_status(node.post('/subscriptions', json_body=subscription(subscriber, logistics_object)), 201)


@requirement('SUB-CREATE-004')
def test_subscription_to_a_type_is_created(node, subscriber):
    body = subscription(subscriber, str(CARGO.Piece), topic_type='LOGISTICS_OBJECT_TYPE')
    expect_status(node.post('/subscriptions', json_body=body), 201)


@requirement('SUB-CREATE-002', 'SUB-GET-004', 'AR-GET-015')
def test_subscription_request_is_readable_by_the_subscriber(node, subscriber, logistics_object):
    response = node.post('/subscriptions', json_body=subscription(subscriber, logistics_object))
    expect_status(response, 201)
    expect_status(node.get(expect_header(response, 'Location')), 200)


@requirement('SUB-CREATE-003')
def test_subscription_request_type_is_returned(node, subscriber, logistics_object):
    response = node.post('/subscriptions', json_body=subscription(subscriber, logistics_object))
    expect_status(response, 201)
    expected = str(API.SubscriptionRequest)
    assert expect_header(response, 'Type') == expected, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {expected}'


@requirement('SUB-CREATE-005')
def test_subscription_with_an_unknown_topic_type_is_invalid(node, subscriber, logistics_object):
    body = subscription(subscriber, logistics_object, topic_type='CONFORMANCE_UNKNOWN_TOPIC_TYPE')
    expect_status(node.post('/subscriptions', json_body=body), 400)


@requirement('SUB-CREATE-006')
def test_subscription_without_authentication_is_rejected(node, subscriber, logistics_object):
    response = node.post('/subscriptions', json_body=subscription(subscriber, logistics_object), authenticated=False)
    expect_status(response, 401)


@requirement('SUB-CREATE-007')
def test_subscription_by_an_organization_without_access_is_forbidden(other_node, data_holder, logistics_object):
    expect_status(other_node.post('/subscriptions', json_body=subscription(data_holder, logistics_object)), 403)


@requirement('SUB-CREATE-008')
def test_subscription_with_an_unsupported_content_type_is_rejected(node):
    response = node.post('/subscriptions', content='LOGISTICS_OBJECT_IDENTIFIER', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


# Subscription information, the node as a subscriber


def proposal(lo_uri: str) -> dict:
    return {'topicType': str(API.LOGISTICS_OBJECT_IDENTIFIER), 'topic': lo_uri}


@requirement('SUB-GET-006', 'SUB-GET-007', 'SUB-GET-009', 'SUB-GET-013')
def test_subscription_information_is_returned(node, logistics_object):
    expect_status(node.get('/subscriptions', params=proposal(logistics_object)), 200)


@requirement('SUB-GET-006', 'SUB-GET-007')
def test_subscription_information_for_a_type_is_returned(node):
    params = {'topicType': str(API.LOGISTICS_OBJECT_TYPE), 'topic': str(CARGO.Piece)}
    expect_status(node.get('/subscriptions', params=params), 200)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('SUB-GET-011')),
    pytest.param('content-language', marks=requirement('SUB-GET-012')),
])
def test_subscription_information_has_header(node, logistics_object, check):
    response = node.get('/subscriptions', params=proposal(logistics_object))
    expect_status(response, 200)
    if check == 'content-type':
        expect_json_ld(response)
    else:
        expect_header(response, 'Content-Language')


@requirement('SUB-GET-003')
def test_proposed_subscriptions_name_the_proposed_object(node, logistics_object):
    response = node.get('/subscriptions', params=proposal(logistics_object))
    expect_status(response, 200)
    data = graph(response)
    subscriptions = list(data.subjects(RDF.type, API.Subscription))
    if not subscriptions:
        pytest.skip('the node returned no subscription for the proposal, which it may')
    for entry in subscriptions:
        topic_types = [str(v) for v in data.objects(entry, API.hasTopicType)]
        topics = [str(v) for v in data.objects(entry, API.hasTopic)]
        assert topic_types == [str(API.LOGISTICS_OBJECT_IDENTIFIER)] and topics == [logistics_object], (
            f'{response!r}: a subscription has topicType {topic_types} and topic {topics}'
        )


@requirement('SUB-GET-014')
def test_subscription_information_without_topic_is_invalid(node):
    expect_status(node.get('/subscriptions', params={'topicType': str(API.LOGISTICS_OBJECT_TYPE)}), 400)


@requirement('SUB-GET-015')
def test_subscription_information_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.get('/subscriptions', params=proposal(logistics_object), authenticated=False), 401)
