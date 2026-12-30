import pytest
from rdflib import URIRef

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status
from onerecord_conformance.flows import (
    ACCEPTED,
    FAILED,
    PENDING,
    REJECTED,
    change,
    decide,
    graph,
    latest_revision,
    operation,
    request_status,
    set_goods_description,
    wait_for_status,
)
from onerecord_conformance.jsonld import API, CARGO
from test_action_requests import status_details
from test_access_delegations import delegation


def created(response) -> str:
    location = response.headers.get('location')
    if response.status != 201 or not location:
        pytest.fail(f'could not create an action request to set up the test: the node answered {response.status}', pytrace=False)
    return location


def history_after_two_transitions(node, logistics_object) -> tuple[list, list]:
    """A delegation request is accepted and then revoked; the history before and after the revocation."""
    request = created(node.post('/access-delegations', json_body=delegation(logistics_object)))
    if wait_for_status(node, request, lambda s: s != PENDING, attempts=3) == PENDING:
        decide(node, request, ACCEPTED)
        wait_for_status(node, request, lambda s: s != PENDING)
    before = status_details(node, request)[3]
    if not before:
        pytest.skip('the node exposes no hasRequestStatusHistory, which it may')
    expect_status(node.delete(request), 204)
    return before, status_details(node, request)[3]


@requirement('AR-004')
def test_status_history_entries_are_complete(node, logistics_object):
    _, after = history_after_two_transitions(node, logistics_object)
    for statuses, since in after:
        assert len(statuses) == 1 and len(since) == 1, f'a RequestStatusEntry has status {statuses} and since {since}'


@requirement('AR-007')
def test_status_history_entries_do_not_change(node, logistics_object):
    before, after = history_after_two_transitions(node, logistics_object)
    missing = [entry for entry in before if entry not in after]
    assert not missing, f'history entries changed or disappeared after a later transition: {missing}; now {after}'


@requirement('AR-008', 'AR-026')
def test_an_accepted_request_that_cannot_be_applied_fails(node, requester, logistics_object):
    """Accepts changes that cannot be applied; which of them a node lets get that far is its own choice."""
    xsd_string = 'http://www.w3.org/2001/XMLSchema#string'
    xsd_boolean = 'http://www.w3.org/2001/XMLSchema#boolean'
    candidates = [
        operation('ADD', logistics_object, CARGO.coload, xsd_boolean, 'not a boolean'),
        operation('DELETE', logistics_object, CARGO.goodsDescription, xsd_string, 'conformance: never written'),
    ]
    for candidate in candidates:
        body = change(logistics_object, latest_revision(node, logistics_object), [candidate])
        response = requester.patch(logistics_object, json_body=body)
        request = response.headers.get('location')
        if response.status != 201 or not request or request_status(node, request) != PENDING:
            continue
        decided = decide(node, request, ACCEPTED)
        status = wait_for_status(node, request, lambda s: s != PENDING)
        if status == PENDING or (status == ACCEPTED and decided.status < 400):
            continue
        assert status == FAILED, f'{request}: accepting it answered {decided.status} and left it {status}, expected {FAILED}'
        response = node.get(request)
        data = graph(response)
        since = [v.toPython() for v in data.objects(URIRef(request), API.hasRequestStatusSince)]
        requested = [v.toPython() for v in data.objects(URIRef(request), API.isRequestedAt)]
        assert len(since) == 1, f'{response!r}: hasRequestStatusSince is {since}'
        assert not requested or since[0] >= requested[0], f'{response!r}: REQUEST_FAILED since {since[0]}, requested at {requested[0]}'
        return
    pytest.skip('the node refuses every change that cannot be applied before it is accepted, so no accepted request '
                'fails while it is processed')


@requirement('AR-PATCH-013')
def test_accepting_a_rejected_request_is_unprocessable(node, requester, logistics_object):
    body = set_goods_description(logistics_object, latest_revision(node, logistics_object), 'conformance: rejected')
    request = created(requester.patch(logistics_object, json_body=body))
    expect_status(decide(node, request, REJECTED), 204)
    assert wait_for_status(node, request, lambda s: s != PENDING) == REJECTED, f'{request} was not rejected'
    expect_status(decide(node, request, ACCEPTED), 422)
