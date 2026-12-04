import uuid

import pytest
from rdflib import RDF

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_status
from onerecord_conformance.flows import graph
from onerecord_conformance.jsonld import API

UNSUPPORTED_MEDIA_TYPE = 'application/x-conformance-unsupported'


def notification(node) -> dict:
    lo = f'https://publisher.conformance.invalid/logistics-objects/{uuid.uuid4()}'
    return {
        '@context': {'api': str(API)},
        '@type': 'api:Notification',
        'api:hasEventType': {'@id': 'api:LOGISTICS_OBJECT_CREATED'},
        'api:hasLogisticsObject': {'@id': lo},
        'api:hasLogisticsObjectType': {
            '@type': 'http://www.w3.org/2001/XMLSchema#anyURI',
            '@value': 'https://onerecord.iata.org/ns/cargo#Piece',
        },
    }


# Notifications endpoint


@requirement('NOTIF-001', 'NOTIF-002', 'NOTIF-005', 'NOTIF-006', 'NOTIF-010', 'NOTIF-018')
def test_notification_is_received(node):
    expect_status(node.post('/notifications', json_body=notification(node)), 204)


@requirement('NOTIF-003')
def test_notification_endpoint_is_open_to_any_authenticated_client(other_node):
    expect_status(other_node.post('/notifications', json_body=notification(other_node)), 204)


@requirement('NOTIF-011')
def test_invalid_notification_is_rejected(node):
    response = node.post('/notifications', content='{"@type": "api:Notification", ', headers={'Content-Type': node.json_ld})
    expect_status(response, 400)


@requirement('NOTIF-012')
def test_notification_without_authentication_is_rejected(node):
    expect_status(node.post('/notifications', json_body=notification(node), authenticated=False), 401)


@requirement('NOTIF-015')
def test_notification_endpoint_rejects_other_methods(node):
    expect_status(node.get('/notifications'), 405)


@requirement('NOTIF-016')
def test_notification_with_an_unsupported_content_type_is_rejected(node):
    response = node.post('/notifications', content='LOGISTICS_OBJECT_CREATED', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


# Server information


@requirement('SI-009')
def test_server_information_with_an_unsupported_media_type_is_rejected(node):
    expect_status(node.get('/', headers={'Accept': UNSUPPORTED_MEDIA_TYPE}), 415)


# Errors and languages


@pytest.mark.parametrize('case', ['not-found', 'not-authenticated'])
@requirement('IG-ERR-001', 'IG-ERR-003')
def test_error_body_explains_the_failure(node, case):
    path = f'/logistics-objects/{uuid.uuid4()}'
    response = node.get(path) if case == 'not-found' else node.get(path, authenticated=False)
    assert response.status >= 400, f'{response!r}: expected an error'
    data = graph(response)
    errors = list(data.subjects(RDF.type, API.Error))
    assert errors, f'{response!r}: the body has no api:Error'
    messages = [m for e in errors for d in data.objects(e, API.hasErrorDetail) for m in data.objects(d, API.hasMessage)]
    assert messages, f'{response!r}: no api:ErrorDetail has an api:hasMessage'


@pytest.mark.parametrize('case', ['server-information', 'logistics-object', 'events', 'audit-trail', 'not-found',
                                  'not-authenticated'])
@requirement('IG-I18N-006')
def test_every_response_has_content_language(node, logistics_object, case):
    response = {
        'server-information': lambda: node.get('/'),
        'logistics-object': lambda: node.get(logistics_object),
        'events': lambda: node.get(f'{logistics_object}/logistics-events'),
        'audit-trail': lambda: node.get(f'{logistics_object}/audit-trail'),
        'not-found': lambda: node.get(f'/logistics-objects/{uuid.uuid4()}'),
        'not-authenticated': lambda: node.get(logistics_object, authenticated=False),
    }[case]()
    expect_header(response, 'Content-Language')


@requirement('IG-OPS-001')
def test_logistics_object_has_cache_control(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    expect_header(response, 'Cache-Control')


# Access control and authentication


@requirement('SEC-ACL-003', 'SEC-ACL-004', 'SEC-ACL-005')
def test_access_is_denied_by_default(other_node, logistics_object):
    expect_status(other_node.get(logistics_object), 403)


@requirement('SEC-AUTH-008')
def test_invalid_token_is_rejected(node, logistics_object):
    response = node.get(logistics_object, headers={'Authorization': 'Bearer conformance-invalid-token'})
    expect_status(response, 401)
