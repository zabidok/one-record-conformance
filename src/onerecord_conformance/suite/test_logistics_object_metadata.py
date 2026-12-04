import uuid

import pytest

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_http_date, expect_json_ld, expect_status


@requirement('LO-HEAD-002', 'LO-HEAD-009')
def test_head_of_a_logistics_object_succeeds(node, logistics_object):
    expect_status(node.head(logistics_object), 200)


@requirement('LO-HEAD-003')
def test_head_has_json_ld_content_type(node, logistics_object):
    response = node.head(logistics_object)
    expect_status(response, 200)
    expect_json_ld(response)


@requirement('LO-HEAD-008')
def test_head_has_last_modified(node, logistics_object):
    response = node.head(logistics_object)
    expect_status(response, 200)
    expect_http_date(response, 'Last-Modified')


@pytest.mark.parametrize('header', [
    pytest.param('Content-Language', marks=requirement('LO-HEAD-004')),
    pytest.param('Type', marks=requirement('LO-HEAD-005')),
    pytest.param('Revision', marks=requirement('LO-HEAD-006')),
    pytest.param('Latest-Revision', marks=requirement('LO-HEAD-007')),
])
def test_head_has_header(node, logistics_object, header):
    response = node.head(logistics_object)
    expect_status(response, 200)
    expect_header(response, header)


@requirement('LO-HEAD-006', 'LO-HEAD-007')
def test_head_revisions_match_get(node, logistics_object):
    head = node.head(logistics_object)
    get = node.get(logistics_object)
    expect_status(head, 200)
    expect_status(get, 200)
    for name in ('Revision', 'Latest-Revision'):
        assert head.headers.get(name) == get.headers.get(name), (
            f'{name} differs: HEAD answered {head.headers.get(name)!r}, GET answered {get.headers.get(name)!r}'
        )


@requirement('LO-HEAD-014')
def test_head_of_an_unknown_logistics_object_is_not_found(node):
    expect_status(node.head(f'/logistics-objects/{uuid.uuid4()}'), 404)


@requirement('LO-HEAD-012')
def test_head_without_authentication_is_rejected(node, logistics_object):
    expect_status(node.head(logistics_object, authenticated=False), 401)
