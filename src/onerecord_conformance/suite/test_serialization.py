import json
import re
from urllib.parse import urlsplit

import pytest
from rdflib import RDF, BNode, URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_status
from onerecord_conformance.flows import apply_change, fixture, graph, latest_revision, publish, set_goods_description
from onerecord_conformance.jsonld import API, CARGO, server_information_values

XSD = 'http://www.w3.org/2001/XMLSchema#'
VERSIONED_IRI = re.compile(r'https://onerecord\.iata\.org/ns/(cargo|api)/\d')
UNSAFE_URI_CHARACTERS = set(' "<>#%{}|\\^~[]`')
RFC3339 = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$')
ORGANIZATION_TYPES = {CARGO.Organization, CARGO.Company, CARGO.Carrier, CARGO.PublicAuthority}


def piece_with_gross_weight() -> dict:
    body = fixture('Piece.json')
    body['cargo:grossWeight'] = {
        '@type': 'cargo:Value',
        'cargo:unit': {'@id': 'https://onerecord.iata.org/ns/code-lists/MeasurementUnitCode#KGM'},
        'cargo:numericalValue': {'@type': XSD + 'double', '@value': '20.0'},
    }
    return body


def gross_weights(node, uri: str) -> list:
    response = node.get(uri)
    expect_status(response, 200)
    return list(graph(response).objects(URIRef(uri), CARGO.grossWeight))


def top_level_nodes(response) -> list[dict]:
    document = json.loads(response.body)
    if isinstance(document, dict) and '@graph' in document:
        return document['@graph']
    return document if isinstance(document, list) else [document]


# JSON-LD documents


@requirement('IG-SER-001')
def test_create_accepts_the_expanded_document_form(node):
    expanded = [{
        '@type': [str(CARGO.Piece)],
        str(CARGO.coload): [{'@type': XSD + 'boolean', '@value': 'false'}],
    }]
    response = node.post('/logistics-objects', json_body=expanded)
    expect_status(response, 201)


@pytest.mark.parametrize('resource', ['logistics-object', 'server-information', 'audit-trail', 'error'])
@requirement('IG-SER-002', 'IG-SER-004')
def test_returned_documents_have_id_and_type(node, logistics_object, resource):
    path = {
        'logistics-object': logistics_object,
        'server-information': '/',
        'audit-trail': f'{logistics_object}/audit-trail',
        'error': f'{logistics_object}-conformance-unknown',
    }[resource]
    response = node.get(path)
    assert response.body, f'{response!r}: no body'
    for item in top_level_nodes(response):
        assert '@id' in item, f'{response!r}: a returned node has no @id: {sorted(item)}'
        assert '@type' in item, f'{response!r}: a returned node has no @type: {sorted(item)}'


@requirement('IG-SER-007', 'IG-SER-012', 'IG-SER-014')
def test_embedded_objects_get_ids(node):
    uri = publish(node, piece_with_gross_weight())
    weights = gross_weights(node, uri)
    assert len(weights) == 1, f'{uri}: grossWeight is {weights}'
    assert not isinstance(weights[0], BNode), f'{uri}: the embedded grossWeight is a blank node, it needs an id'


@requirement('IG-SER-010')
def test_embedded_object_ids_are_unique(node):
    first, second = publish(node, piece_with_gross_weight()), publish(node, piece_with_gross_weight())
    ids = gross_weights(node, first) + gross_weights(node, second)
    assert len(set(ids)) == 2, f'two pieces share embedded object ids: {ids}'


@requirement('IG-SER-011', 'IG-SER-016', 'IG-SER-015')
def test_embedded_object_ids_are_stable(node):
    uri = publish(node, piece_with_gross_weight())
    before = gross_weights(node, uri)
    assert before == gross_weights(node, uri), f'{uri}: the embedded object id changed between two reads'
    apply_change(node, uri, set_goods_description(uri, latest_revision(node, uri), 'conformance: unrelated change'))
    assert before == gross_weights(node, uri), f'{uri}: the embedded object id changed after a change of another property'


@requirement('IG-SER-017', 'IG-SER-018')
def test_text_round_trips_as_utf8(node):
    text = 'Zürich → 東京 ✈ Ünïcödé'
    body = fixture('Piece.json')
    body['cargo:goodsDescription'] = text
    uri = publish(node, body)
    response = node.get(uri)
    expect_status(response, 200)
    response.body.decode('utf-8')
    values = [str(v) for v in graph(response).objects(URIRef(uri), CARGO.goodsDescription)]
    assert values == [text], f'{response!r}: goodsDescription came back as {values}, expected {text!r}'


@requirement('IG-SER-021')
def test_returned_date_times_follow_rfc3339(node, logistics_object):
    response = node.patch(logistics_object, json_body=set_goods_description(
        logistics_object, latest_revision(node, logistics_object), 'conformance: dates'))
    expect_status(response, 201)
    location = expect_header(response, 'Location')
    details = node.get(location)
    expect_status(details, 200)
    values = [str(v) for v in graph(details).objects(URIRef(location), API.isRequestedAt)]
    assert values, f'{details!r}: api:isRequestedAt is missing'
    for value in values:
        assert RFC3339.match(value), f'{details!r}: api:isRequestedAt {value!r} is not an RFC 3339 date-time'


# Data model


@requirement('IG-DM-002', 'IG-DM-001')
def test_documents_do_not_use_versioned_iris(node, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    found = VERSIONED_IRI.findall(response.body.decode('utf-8').replace('\\/', '/'))
    assert not found, f'{response!r}: the logistics object uses versioned ontology IRIs'


@requirement('IG-DM-004')
def test_data_invalid_against_the_ontology_is_rejected(node):
    body = fixture('Piece.json')
    body['cargo:coload'] = {'@type': XSD + 'boolean', '@value': 'neither true nor false'}
    expect_status(node.post('/logistics-objects', json_body=body), 400)


@requirement('IG-DM-006', 'IG-DM-007')
def test_supported_ontologies_are_listed_without_version(server_information):
    values = server_information_values(server_information, API.hasSupportedOntology)
    assert 'https://onerecord.iata.org/ns/cargo' in values, (
        f'api:hasSupportedOntology is {values}, expected it to include https://onerecord.iata.org/ns/cargo'
    )
    versioned = [v for v in values if VERSIONED_IRI.match(v)]
    assert not versioned, f'api:hasSupportedOntology contains versioned IRIs {versioned}'


@requirement('IG-DM-008', 'IG-DM-009')
def test_supported_ontology_versions_are_listed(server_information):
    values = server_information_values(server_information, API.hasSupportedOntologyVersion)
    cargo = [v for v in values if v.startswith('https://onerecord.iata.org/ns/cargo/')]
    assert cargo and all(VERSIONED_IRI.match(v) for v in cargo), (
        f'api:hasSupportedOntologyVersion is {values}, expected a versioned cargo ontology IRI'
    )


# URIs


@requirement('CON-001', 'CON-003', 'CON-005')
def test_logistics_object_uri_is_an_absolute_uri_under_the_server(node):
    response = node.post('/logistics-objects', json_body=fixture('Piece.json'))
    expect_status(response, 201)
    location = expect_header(response, 'Location')
    parts = urlsplit(location)
    base = urlsplit(node.config.base_url)
    assert parts.scheme in ('http', 'https') and parts.netloc == base.netloc, f'Location {location} is not on {base.netloc}'
    prefix = base.path.rstrip('/') + '/logistics-objects/'
    assert parts.path.startswith(prefix) and len(parts.path) > len(prefix) and not parts.query and not parts.fragment, (
        f'Location {location} is not {{baseURL}}/logistics-objects/{{logisticsObjectId}}'
    )


@requirement('CON-002')
def test_logistics_object_uri_does_not_change(node, logistics_object):
    apply_change(node, logistics_object, set_goods_description(
        logistics_object, latest_revision(node, logistics_object), 'conformance: same uri'))
    response = node.get(logistics_object)
    expect_status(response, 200)
    assert (URIRef(logistics_object), RDF.type, CARGO.Piece) in graph(response), (
        f'{response!r}: after a change the object is no longer served as {logistics_object}'
    )


@requirement('CON-004', 'CON-006')
def test_data_holder_is_an_organization(node, server_information):
    holders = server_information_values(server_information, API.hasDataHolder)
    assert len(holders) == 1, f'api:hasDataHolder is {holders}'
    response = node.get(holders[0])
    expect_status(response, 200)
    types = set(graph(response).objects(URIRef(holders[0]), RDF.type))
    assert types & ORGANIZATION_TYPES, f'{response!r}: the data holder has types {sorted(types)}, not an Organization'


@pytest.mark.parametrize('rule', [
    pytest.param('safe-characters', marks=requirement('IG-URI-002', 'IG-URI-003')),
    pytest.param('kebab-case', marks=requirement('IG-URI-004')),
])
def test_logistics_object_uri_is_url_friendly(node, logistics_object, rule):
    path = urlsplit(logistics_object).path
    if rule == 'safe-characters':
        assert not set(path) & UNSAFE_URI_CHARACTERS, f'{logistics_object} contains unsafe characters'
    else:
        assert re.fullmatch(r'[a-z0-9/\-]+', path), f'{logistics_object} has characters beyond lower case, digits, / and -'
