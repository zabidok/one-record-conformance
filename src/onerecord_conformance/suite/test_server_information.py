from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_header, expect_http_date, expect_json_ld, expect_status
from onerecord_conformance.jsonld import API, server_information_values


@requirement('SI-001', 'SI-003')
def test_server_information_is_served_at_the_root(node):
    response = node.get('/')
    expect_status(response, 200)
    server_information_values(response, API.hasSupportedApiVersion)


@requirement('SI-011')
def test_server_information_has_json_ld_content_type(server_information):
    expect_json_ld(server_information)


@requirement('SI-012')
def test_server_information_has_content_language(server_information):
    expect_header(server_information, 'Content-Language')


@requirement('SI-013')
def test_server_information_has_last_modified(server_information):
    expect_http_date(server_information, 'Last-Modified')


@requirement('SI-008')
def test_server_information_rejects_other_methods(node):
    response = node.request('PUT', '/', json_body={})
    expect_status(response, 405)


@requirement('IG-VER-005')
def test_supported_api_versions_include_the_tested_version(server_information, node_config):
    versions = server_information_values(server_information, API.hasSupportedApiVersion)
    assert node_config.api_version in versions, (
        f'api:hasSupportedApiVersion is {versions}, expected it to include {node_config.api_version}'
    )


@requirement('IG-I18N-002', 'IG-I18N-003')
def test_supported_languages_include_american_english(server_information):
    languages = server_information_values(server_information, API.hasSupportedLanguage)
    assert languages, 'api:hasSupportedLanguage is missing'
    assert 'en-US' in languages, f'api:hasSupportedLanguage is {languages}, expected it to include en-US'
