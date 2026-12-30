"""JSON Web Tokens, checked with tokens the operator mints with an issuer the node trusts."""
import pytest

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status


def with_token(node, token: str):
    return node.get('/', headers={'Authorization': f'Bearer {token}'})


@pytest.fixture
def tokens(node, node_config) -> dict:
    if 'valid' not in node_config.tokens:
        pytest.skip('needs tokens in the node configuration: a valid JWT of an issuer the node trusts, and broken ones')
    expect_status(with_token(node, node_config.tokens['valid']), 200)
    return node_config.tokens


@requirement('SEC-AUTH-002')
def test_an_expired_token_is_rejected(node, tokens):
    if 'expired' not in tokens:
        pytest.skip('needs tokens.expired in the node configuration')
    expect_status(with_token(node, tokens['expired']), 401)


@requirement('SEC-AUTH-001')
def test_a_token_without_the_required_claims_is_rejected(node, tokens):
    broken = [name for name in ('without_expiry', 'without_issuer', 'without_agent') if name in tokens]
    if not broken:
        pytest.skip('needs tokens.without_expiry, tokens.without_issuer or tokens.without_agent in the node configuration')
    answers = {name: with_token(node, tokens[name]).status for name in broken}
    assert set(answers.values()) == {401}, f'tokens missing a required claim were answered {answers}'
