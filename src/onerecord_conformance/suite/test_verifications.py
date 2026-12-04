import uuid

import pytest
from rdflib import RDF

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_json_ld, expect_status
from onerecord_conformance.flows import graph, latest_revision
from onerecord_conformance.jsonld import API


def verification(lo_uri: str, revision: int) -> dict:
    return {
        '@context': {'api': str(API), 'xsd': 'http://www.w3.org/2001/XMLSchema#'},
        '@type': 'api:Verification',
        'api:hasLogisticsObject': {'@id': lo_uri},
        'api:hasError': [{
            '@type': 'api:Error',
            'api:hasTitle': 'conformance test: goodsDescription is empty',
            'api:hasSeverity': {'@id': 'api:WARNING'},
            'api:hasErrorDetail': {
                '@type': 'api:ErrorDetail',
                'api:hasProperty': {'@value': 'https://onerecord.iata.org/ns/cargo#goodsDescription', '@type': 'xsd:anyURI'},
            },
        }],
        'api:hasRevision': {'@type': 'http://www.w3.org/2001/XMLSchema#positiveInteger', '@value': str(revision)},
    }


def request_verification(node, lo_uri: str):
    return node.post(lo_uri, json_body=verification(lo_uri, latest_revision(node, lo_uri)))


@requirement('VR-006')
def test_verification_request_is_created(node, logistics_object):
    expect_status(request_verification(node, logistics_object), 201)


@requirement('VR-002')
def test_verification_request_location_is_returned(node, logistics_object):
    response = request_verification(node, logistics_object)
    expect_status(response, 201)
    expect_status(node.get(expect_header(response, 'Location')), 200)


@requirement('VR-003')
def test_verification_request_type_is_returned(node, logistics_object):
    response = request_verification(node, logistics_object)
    expect_status(response, 201)
    expected = str(API.VerificationRequest)
    assert expect_header(response, 'Type') == expected, f'{response!r}: Type is {response.headers.get("Type")!r}, expected {expected}'


@requirement('VR-014')
def test_verification_request_is_in_the_audit_trail(node, logistics_object):
    response = request_verification(node, logistics_object)
    expect_status(response, 201)
    location = expect_header(response, 'Location')
    trail = node.get(f'{logistics_object}/audit-trail')
    expect_status(trail, 200)
    data = graph(trail)
    listed = [str(r) for t in data.subjects(RDF.type, API.AuditTrail) for r in data.objects(t, API.hasActionRequest)]
    assert location in listed, f'{trail!r}: the audit trail does not link {location}'


@requirement('VR-007')
def test_verification_that_is_not_json_ld_is_invalid(node, logistics_object):
    response = node.post(logistics_object, content='{"@type": "api:Verification", ', headers={'Content-Type': node.json_ld})
    expect_status(response, 400)


@pytest.mark.parametrize('check', [
    pytest.param('content-type', marks=requirement('VR-004')),
    pytest.param('content-language', marks=requirement('VR-005')),
])
def test_refused_verification_has_error_headers(node, logistics_object, check):
    body = verification(logistics_object, latest_revision(node, logistics_object))
    del body['api:hasError']
    response = node.post(logistics_object, json_body=body)
    assert response.status >= 400, f'{response!r}: expected an error response to inspect'
    if check == 'content-type':
        expect_json_ld(response)
    else:
        expect_header(response, 'Content-Language')


@requirement('VR-008')
def test_verification_without_authentication_is_rejected(node, logistics_object):
    response = node.post(logistics_object, json_body=verification(logistics_object, 1), authenticated=False)
    expect_status(response, 401)


@requirement('VR-009')
def test_verification_by_an_organization_without_access_is_forbidden(other_node, logistics_object):
    expect_status(other_node.post(logistics_object, json_body=verification(logistics_object, 1)), 403)


@requirement('VR-010')
def test_verification_of_an_unknown_object_is_not_found(node):
    unknown = node.config.url(f'/logistics-objects/{uuid.uuid4()}')
    expect_status(node.post(unknown, json_body=verification(unknown, 1)), 404)


@requirement('VR-011')
def test_verification_with_an_unsupported_content_type_is_rejected(node, logistics_object):
    response = node.post(logistics_object, content='goodsDescription is empty', headers={'Content-Type': 'text/plain'})
    expect_status(response, 415)


@requirement('AR-011')
def test_verification_request_is_acknowledged_only_by_the_holder(other_node, node, logistics_object):
    response = request_verification(node, logistics_object)
    expect_status(response, 201)
    location = expect_header(response, 'Location')
    refused = other_node.patch(location, params={'status': str(API.REQUEST_ACKNOWLEDGED)},
                               headers={'Content-Type': other_node.json_ld})
    expect_status(refused, 403)
