import pytest

from onerecord_conformance.config import ConfigError, parse_config


@pytest.mark.parametrize('extra', [{'receiver': {'listen': '8999'}}, {'tokens': {'expird': 'x'}}])
def test_a_mistyped_section_is_refused(extra):
    with pytest.raises(ConfigError):
        parse_config({'base_url': 'http://node'} | extra)
