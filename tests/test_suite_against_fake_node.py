import json
import subprocess
import sys

import pytest

from fake_node import CLIENT_ID, CLIENT_SECRET, TOKEN, FakeNode


# The fake node implements only what these suite modules need.
FAKE_NODE_SCOPE = ('-k', 'test_server_information or test_versioning or test_logistics_object_metadata or test_not_found')
BEARER = 'auth:\n  type: bearer\n  token: ${FAKE_NODE_TOKEN}\n'


def run_suite(tmp_path, node: FakeNode, *extra: str, auth: str = BEARER, scope: tuple[str, ...] = FAKE_NODE_SCOPE) -> tuple[int, dict, str]:
    config = tmp_path / 'node.yaml'
    config.write_text(f'base_url: {node.base_url}\n{auth}')
    report_dir = tmp_path / 'report'
    completed = subprocess.run(
        [sys.executable, '-m', 'onerecord_conformance.cli', 'run', str(config), '--report-dir', str(report_dir), *scope, *extra],
        capture_output=True,
        text=True,
        env={'FAKE_NODE_TOKEN': TOKEN, 'FAKE_NODE_SECRET': CLIENT_SECRET, 'PATH': ''},
        timeout=120,
    )
    report = json.loads((report_dir / 'report.json').read_text()) if (report_dir / 'report.json').exists() else {}
    return completed.returncode, report, completed.stdout + completed.stderr


def statuses(report: dict) -> dict[str, str]:
    return {entry['id']: entry['status'] for entry in report['requirements'] if not entry['reason']}


def test_a_conformant_node_passes_every_test(tmp_path):
    with FakeNode() as node:
        code, report, output = run_suite(tmp_path, node)
    assert code == 0, output
    tested = {i: s for i, s in statuses(report).items() if s != 'not_tested'}
    assert tested, output
    assert set(tested.values()) == {'passed'}, output
    assert (tmp_path / 'report' / 'report.html').read_text().startswith('<!DOCTYPE html>')


def test_a_missing_header_fails_its_requirement_only(tmp_path):
    with FakeNode(defects=frozenset({'content-language'})) as node:
        code, report, output = run_suite(tmp_path, node)
    assert code == 1, output
    failed = {i for i, s in statuses(report).items() if s == 'failed'}
    assert failed == {'SI-012'}, output


def test_a_node_without_authentication_fails_the_401_requirements(tmp_path):
    with FakeNode(defects=frozenset({'authentication'})) as node:
        code, report, output = run_suite(tmp_path, node)
    assert code == 1, output
    failed = {i for i, s in statuses(report).items() if s == 'failed'}
    assert failed == {'LO-HEAD-012'}, output


def test_failures_carry_the_http_exchange_without_credentials(tmp_path):
    with FakeNode(defects=frozenset({'authentication'})) as node:
        _, report, _ = run_suite(tmp_path, node)
    entry = next(e for e in report['requirements'] if e['id'] == 'LO-HEAD-012')
    exchanges = [x for t in entry['tests'] for x in t['exchanges']]
    assert exchanges
    assert TOKEN not in json.dumps(report)


@pytest.mark.parametrize('profile, level', [('core', 'SHOULD'), ('recommended', 'MAY')])
def test_profile_leaves_weaker_levels_untested(tmp_path, profile, level):
    with FakeNode() as node:
        code, report, output = run_suite(tmp_path, node, '--profile', profile)
    assert code == 0, output
    levels = {e['id']: e['level'] for e in report['requirements']}
    weaker = [i for i, s in statuses(report).items() if levels[i] == level and s != 'not_tested']
    assert weaker == [], output


def test_client_credentials_obtain_the_token(tmp_path):
    with FakeNode() as node:
        auth = (
            f'auth:\n  type: client_credentials\n  token_url: {node.base_url}/token\n'
            f'  client_id: {CLIENT_ID}\n  client_secret: ${{FAKE_NODE_SECRET}}\n'
        )
        code, report, output = run_suite(tmp_path, node, auth=auth)
    assert code == 0, output
    assert CLIENT_SECRET not in json.dumps(report)


# The four subscription tests a node answers when the token may subscribe for its own organization only.
SUBSCRIPTION_SCOPE = ('-k', 'test_subscription_to_an_existing_object_is_created or test_subscription_to_a_type_is_created or test_subscription_request_is_readable_by_the_subscriber or test_subscription_request_type_is_returned')
PARTNER = 'https://partner.example/organizations/conformance'


def test_subscriptions_are_made_for_the_configured_organization(tmp_path):
    with FakeNode(token_organization=PARTNER) as node:
        code, report, output = run_suite(tmp_path, node, auth=BEARER + f'organization: {PARTNER}\n', scope=SUBSCRIPTION_SCOPE)
    assert code == 0, output
    assert {statuses(report)[i] for i in ('SUB-CREATE-002', 'SUB-CREATE-003', 'SUB-CREATE-004', 'SUB-GET-001')} == {'passed'}, output


def test_without_an_organization_subscriptions_are_made_for_the_data_holder(tmp_path):
    with FakeNode(token_organization=PARTNER) as node:
        code, report, output = run_suite(tmp_path, node, scope=SUBSCRIPTION_SCOPE)
    assert code == 1, output
    assert statuses(report)['SUB-CREATE-004'] == 'failed', output


def test_an_unverifiable_requirement_is_skipped_with_its_reason(tmp_path):
    with FakeNode() as node:
        _, report, _ = run_suite(tmp_path, node)
    entry = next(e for e in report['requirements'] if e['id'] == 'SI-006')
    assert entry['status'] == 'skipped' and entry['reason']
    assert entry['reason'] in (tmp_path / 'report' / 'report.html').read_text()
