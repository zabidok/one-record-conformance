from __future__ import annotations

from pathlib import Path

import pytest

from .auth import TokenProvider
from .catalog import Catalog, load_catalog
from .client import ExchangeLog, NodeClient, Response
from .config import NodeConfig, load_config
from .flows import fixture, grant, publish
from .receiver import NotificationReceiver
from .report import RequirementResults, ShapeResults, write_report
from .shacl import SHAPE_FILES

PROFILES = {
    'core': frozenset({'MUST', 'MUST NOT'}),
    'recommended': frozenset({'MUST', 'MUST NOT', 'SHOULD', 'SHOULD NOT'}),
    'all': frozenset({'MUST', 'MUST NOT', 'SHOULD', 'SHOULD NOT', 'MAY'}),
}

STATE_KEY = pytest.StashKey['ConformanceState']()


class ConformanceState:
    def __init__(self, catalog: Catalog, node_config: NodeConfig | None, report_dir: Path | None, profile: str):
        self.catalog = catalog
        self.node_config = node_config
        self.report_dir = report_dir
        self.profile = profile
        self.log = ExchangeLog()
        self.results = RequirementResults(catalog)
        self.shape_results = ShapeResults()


def pytest_addoption(parser):
    group = parser.getgroup('one-record-conformance')
    group.addoption('--node-config', help='YAML file describing the ONE Record node under test')
    group.addoption('--report-dir', help='directory for report.json and report.html')
    group.addoption('--profile', choices=sorted(PROFILES), default='all',
                    help='core: MUST only; recommended: MUST and SHOULD; all: everything (default)')
    group.addoption('--spec-version', default='2.3.0', help='ONE Record API version of the requirement catalog')


def pytest_configure(config):
    config.addinivalue_line('markers', 'requirement(*ids): catalog ids of the requirements the test checks')
    config.addinivalue_line('markers', 'shape(name): packaged SHACL shape file the test validates against')
    node_config_path = config.getoption('--node-config')
    report_dir = config.getoption('--report-dir')
    config.stash[STATE_KEY] = ConformanceState(
        catalog=load_catalog(config.getoption('--spec-version')),
        node_config=load_config(node_config_path) if node_config_path else None,
        report_dir=Path(report_dir) if report_dir else None,
        profile=config.getoption('--profile'),
    )


def pytest_collection_modifyitems(session, config, items):
    state = config.stash[STATE_KEY]
    allowed_levels = PROFILES[state.profile]
    problems = []
    selected, deselected = [], []
    for item in items:
        ids = _requirement_ids(item)
        shapes = _shape_names(item)
        if shapes:
            if ids or len(shapes) != 1:
                problems.append(f'{item.nodeid}: a @shape test names exactly one shape and no requirement')
            elif shapes[0] not in SHAPE_FILES:
                problems.append(f'{item.nodeid}: unknown shape {shapes[0]}')
            else:
                selected.append(item)
            continue
        if not ids:
            problems.append(f'{item.nodeid}: no @requirement or @shape marker')
            continue
        unknown = [i for i in ids if i not in state.catalog]
        if unknown:
            problems.append(f'{item.nodeid}: unknown requirement id(s) {", ".join(unknown)}')
            continue
        requirements = [state.catalog[i] for i in ids]
        untestable = [r.id for r in requirements if r.status == 'normal' and not r.testable]
        if untestable:
            problems.append(f'{item.nodeid}: requirement(s) not testable against a server: {", ".join(untestable)}')
            continue
        unverifiable = [r.id for r in requirements if r.unverifiable]
        if unverifiable:
            problems.append(f'{item.nodeid}: requirement(s) listed as unverifiable: {", ".join(unverifiable)}')
            continue
        if not any(r.level in allowed_levels for r in requirements):
            deselected.append(item)
            continue
        for r in requirements:
            if r.status == 'disputed':
                item.add_marker(pytest.mark.skip(reason=f'{r.id} is disputed: {r.note}'))
            elif r.status in ('duplicate', 'informative'):
                problems.append(f'{item.nodeid}: {r.id} is {r.status}; mark the test with the primary requirement')
        selected.append(item)
    if problems:
        raise pytest.UsageError('requirement markers are invalid:\n  ' + '\n  '.join(problems))
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    state = item.config.stash[STATE_KEY]
    ids = _requirement_ids(item)
    shapes = _shape_names(item)
    if not ids and not shapes:
        return
    if report.when == 'call' or (report.when == 'setup' and not report.passed):
        message = ''
        if report.skipped and isinstance(report.longrepr, tuple):
            message = str(report.longrepr[2])
        elif report.failed:
            message = report.longreprtext
        outcome_name = report.outcome
        if report.when == 'setup' and report.failed:
            outcome_name = 'error'
        exchanges = [e.as_dict() for e in state.log.exchanges]
        for requirement_id in ids:
            state.results.add(requirement_id, item.nodeid, outcome_name, message, exchanges)
        for name in shapes:
            shacl_results = dict(item.user_properties).get('shacl_results', [])
            state.shape_results.add(name, item.nodeid, outcome_name, message, exchanges, shacl_results)


def pytest_sessionfinish(session, exitstatus):
    state = session.config.stash.get(STATE_KEY, None)
    if state is None or state.report_dir is None:
        return
    write_report(state.results, state.shape_results, state.report_dir, state.node_config, state.profile)


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    state = config.stash.get(STATE_KEY, None)
    if state is None or not (state.results.has_results() or state.shape_results.has_results()):
        return
    summary = state.results.summary()
    terminalreporter.section('ONE Record conformance')
    for level, counts in summary['by_level'].items():
        terminalreporter.write_line(
            f"{level:<11} passed {counts['passed']:>3}  failed {counts['failed']:>3}  "
            f"skipped {counts['skipped']:>3}  not tested {counts['not_tested']:>3}  of {counts['total']}"
        )
    for name, status in state.shape_results.statuses().items():
        terminalreporter.write_line(f'data shape {name}: {status}')
    if state.report_dir:
        terminalreporter.write_line(f'report: {state.report_dir / "report.html"}')


def _shape_names(item) -> list[str]:
    names = []
    for marker in item.iter_markers(name='shape'):
        names.extend(marker.args)
    return names


def _requirement_ids(item) -> list[str]:
    ids = []
    for marker in item.iter_markers(name='requirement'):
        ids.extend(marker.args)
    return ids


@pytest.fixture(scope='session')
def conformance_state(request) -> ConformanceState:
    return request.config.stash[STATE_KEY]


@pytest.fixture(scope='session')
def node_config(conformance_state) -> NodeConfig:
    if conformance_state.node_config is None:
        pytest.fail('no node configured: pass --node-config node.yaml', pytrace=False)
    return conformance_state.node_config


@pytest.fixture(scope='session')
def node(node_config, conformance_state):
    tokens = TokenProvider(node_config.auth, timeout=node_config.timeout, verify=node_config.verify_tls)
    client = NodeClient(node_config, tokens, conformance_state.log)
    yield client
    client.close()


@pytest.fixture(scope='session')
def other_node(node_config, conformance_state):
    """A client of another organization that has not been granted access to what the suite publishes."""
    if node_config.other_auth is None:
        pytest.skip('needs other_auth in the node configuration: credentials of a second organization')
    tokens = TokenProvider(node_config.other_auth, timeout=node_config.timeout, verify=node_config.verify_tls)
    client = NodeClient(node_config, tokens, conformance_state.log)
    yield client
    client.close()


@pytest.fixture
def requester(node, other_node, node_config, logistics_object):
    """The second organization, granted read and change access to `logistics_object` by its holder.

    Its change requests are not the holder's, so they stay pending until the holder decides them.
    """
    if node_config.other_organization is None:
        pytest.skip('needs other_organization in the node configuration: the organization other_auth acts for')
    grant(node, logistics_object, node_config.other_organization, ['GET_LOGISTICS_OBJECT', 'PATCH_LOGISTICS_OBJECT'])
    return other_node


@pytest.fixture(scope='session')
def third_node(node_config, conformance_state):
    """A client of a third organization with no access to what the suite publishes."""
    if node_config.third_auth is None or node_config.third_organization is None:
        pytest.skip('needs third_auth and third_organization in the node configuration: a third organization')
    tokens = TokenProvider(node_config.third_auth, timeout=node_config.timeout, verify=node_config.verify_tls)
    client = NodeClient(node_config, tokens, conformance_state.log)
    yield client
    client.close()


@pytest.fixture(scope='session')
def receiver(node_config):
    """The notification endpoint of the second organization, served by the suite."""
    if node_config.receiver is None or node_config.other_organization is None:
        pytest.skip('needs receiver, other_auth and other_organization in the node configuration: '
                    'the suite receives notifications as the second organization')
    server = NotificationReceiver(node_config.receiver.host, node_config.receiver.port)
    yield server
    server.close()


@pytest.fixture(autouse=True)
def _fresh_exchange_log(conformance_state):
    conformance_state.log.clear()


@pytest.fixture(scope='session')
def server_information(node) -> Response:
    response = node.get('/')
    if response.status != 200:
        pytest.fail(f'GET / answered {response.status}; server information is needed by this test', pytrace=False)
    return response


@pytest.fixture
def logistics_object(node):
    """Publish a Piece taken from the specification's example and return its URI."""
    return publish(node, fixture('Piece.json'))
