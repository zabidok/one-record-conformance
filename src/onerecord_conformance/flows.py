"""Steps that several tests share: publishing, requesting changes, deciding action requests."""
from __future__ import annotations

import copy
import json
import time
from datetime import datetime, timezone
from functools import cache
from importlib import resources

import pytest
from rdflib import XSD, Graph, URIRef

from .client import NodeClient, Response
from .jsonld import API, CARGO, parse

PENDING = str(API.REQUEST_PENDING)
ACCEPTED = str(API.REQUEST_ACCEPTED)
REJECTED = str(API.REQUEST_REJECTED)
REVOKED = str(API.REQUEST_REVOKED)
FAILED = str(API.REQUEST_FAILED)

CHANGE_CONTEXT = {
    'cargo': str(CARGO),
    'api': str(API),
    'xsd': str(XSD),
    'api:hasDatatype': {'@type': 'xsd:anyURI'},
    'api:p': {'@type': 'xsd:anyURI'},
}


@cache
def _fixture_text(name: str) -> str:
    return resources.files('onerecord_conformance').joinpath('fixtures', name).read_text(encoding='utf-8')


def fixture(name: str) -> dict:
    return copy.deepcopy(json.loads(_fixture_text(name)))


def publish(node: NodeClient, body: dict) -> str:
    """Publish a logistics object as a precondition of a test and return its URI."""
    response = node.post('/logistics-objects', json_body=body)
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(
            f'could not publish a {body.get("@type")} to set up the test: POST /logistics-objects answered '
            f'{response.status}{"" if location else " without Location"}; '
            'the configured credentials must be allowed to publish',
            pytrace=False,
        )
    return location


def graph(response: Response) -> Graph:
    return parse(response.body, base=str(response.raw.request.url))


def utc_stamp(moment: datetime) -> str:
    """The query parameter format the specification uses: YYYYMMDDThhmmssZ."""
    return moment.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def operation(op: str, subject: str, predicate: URIRef, datatype: str, value: str) -> dict:
    return {
        '@type': 'api:Operation',
        'api:op': {'@id': f'api:{op}'},
        'api:s': subject,
        'api:p': str(predicate),
        'api:o': [{'@type': 'api:OperationObject', 'api:hasDatatype': datatype, 'api:hasValue': value}],
    }


def change(lo_uri: str, revision: int, operations: list[dict], description: str = 'conformance test') -> dict:
    return {
        '@context': CHANGE_CONTEXT,
        '@type': 'api:Change',
        'api:hasLogisticsObject': {'@id': lo_uri},
        'api:hasDescription': description,
        'api:hasOperation': operations,
        'api:hasRevision': {'@type': str(XSD.positiveInteger), '@value': str(revision)},
    }


def set_goods_description(lo_uri: str, revision: int, text: str) -> dict:
    return change(lo_uri, revision, [operation('ADD', lo_uri, CARGO.goodsDescription, str(XSD.string), text)])


def latest_revision(node: NodeClient, uri: str) -> int:
    response = node.get(uri)
    if response.status != 200:
        pytest.fail(f'GET {uri} answered {response.status}; the test needs the logistics object', pytrace=False)
    value = response.headers.get('Latest-Revision', '')
    if not value.strip().isdigit():
        pytest.fail(f'GET {uri} has no numeric Latest-Revision header ({value!r})', pytrace=False)
    return int(value)


def request_status(node: NodeClient, action_request: str) -> str | None:
    response = node.get(action_request)
    if response.status != 200:
        return None
    values = list(graph(response).objects(URIRef(action_request), API.hasRequestStatus))
    return str(values[0]) if values else None


def decide(node: NodeClient, action_request: str, status: str) -> Response:
    """Update the status of an action request; the request has no body but names its Content-Type."""
    return node.patch(action_request, params={'status': status}, headers={'Content-Type': node.json_ld})


def apply_change(node: NodeClient, lo_uri: str, body: dict) -> str:
    """Request a change as the holder and make sure it is accepted; return the ChangeRequest URI.

    A holder's own request SHOULD be accepted directly; when it stays pending, the holder accepts it.
    """
    response = node.patch(lo_uri, json_body=body)
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(
            f'could not change {lo_uri} to set up the test: PATCH answered {response.status}', pytrace=False
        )
    status = wait_for_status(node, location, lambda s: s != PENDING, attempts=3)
    if status == PENDING:
        decided = decide(node, location, ACCEPTED)
        if decided.status not in (200, 204):
            pytest.fail(f'could not accept {location} as the holder: PATCH answered {decided.status}', pytrace=False)
        status = wait_for_status(node, location, lambda s: s != PENDING)
    if status != ACCEPTED:
        pytest.fail(f'the holder\'s change request {location} ended as {status}, not accepted', pytrace=False)
    return location


def grant(holder: NodeClient, lo_uri: str, organization: str, permissions: list[str]) -> str:
    """Delegate access to a logistics object as its holder, accepting the delegation request if it stays pending."""
    body = {
        '@context': {'api': str(API)},
        '@type': 'api:AccessDelegation',
        'api:hasDescription': 'conformance: access for the second organization',
        'api:hasPermission': [{'@id': f'api:{p}'} for p in permissions],
        'api:isRequestedFor': [{'@id': organization}],
        'api:notifyRequestStatusChange': False,
        'api:hasLogisticsObject': [{'@id': lo_uri}],
    }
    response = holder.post('/access-delegations', json_body=body)
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(
            f'could not delegate access to {lo_uri} to set up the test: POST /access-delegations answered {response.status}',
            pytrace=False,
        )
    status = wait_for_status(holder, location, lambda s: s != PENDING, attempts=3)
    if status == PENDING:
        decided = decide(holder, location, ACCEPTED)
        if decided.status not in (200, 204):
            pytest.fail(f'could not accept {location} as the holder: PATCH answered {decided.status}', pytrace=False)
        status = wait_for_status(holder, location, lambda s: s != PENDING)
    if status != ACCEPTED:
        pytest.fail(f'the access delegation request {location} ended as {status}, not accepted', pytrace=False)
    return location


def wait_for_status(node: NodeClient, action_request: str, done, attempts: int = 10) -> str | None:
    status = None
    for attempt in range(attempts):
        status = request_status(node, action_request)
        if status is not None and done(status):
            return status
        time.sleep(0.3 * (attempt + 1))
    return status
