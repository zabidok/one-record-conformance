from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_json_ld, expect_status
from onerecord_conformance.client import JSON_LD
from onerecord_conformance.jsonld import API, server_information_values


def version_key(version: str) -> tuple:
    return tuple(int(part) if part.isdigit() else 0 for part in version.split('.'))


def expect_version(response, version: str) -> None:
    value = expect_header(response, 'Content-Type')
    expect_json_ld(response)
    announced = response.media_type_parameters.get('version')
    assert announced == version, (
        f'{response!r}: Content-Type is {value!r}, expected the selected API version as "; version={version}"'
    )


@requirement('IG-VER-003')
def test_server_information_announces_the_selected_version(node, node_config):
    response = node.get('/')
    expect_status(response, 200)
    expect_version(response, node_config.api_version)


@requirement('IG-VER-003', 'LO-GET-013')
def test_logistics_object_announces_the_selected_version(node, node_config, logistics_object):
    response = node.get(logistics_object)
    expect_status(response, 200)
    expect_version(response, node_config.api_version)


@requirement('IG-VER-004')
def test_highest_version_is_used_when_none_is_requested(node, server_information):
    supported = server_information_values(server_information, API.hasSupportedApiVersion)
    highest = max(supported, key=version_key)
    response = node.get('/', headers={'Accept': JSON_LD})
    expect_status(response, 200)
    expect_version(response, highest)
