import json
from importlib import resources

import pytest
from rdflib import Graph

from fake_node import FakeNode
from onerecord_conformance import roundtrip, shacl
from test_suite_against_fake_node import run_suite

SHAPE_TESTS = ('-k', 'test_waybill_shapes')


def house_sample() -> dict:
    return json.loads(resources.files('onerecord_conformance').joinpath('fixtures', 'sample-house-waybill.jsonld').read_text())


def results_of(document: dict, shape: str) -> list[shacl.ShaclResult]:
    return shacl.check(Graph().parse(data=json.dumps(document), format='json-ld'), shape)


def test_the_valid_iata_sample_conforms():
    assert results_of(shacl.sample('2026-07', 'sample-waybill-valid.jsonld'), 'air-waybill-2026-07') == []


def test_the_iata_error_sample_gives_the_documented_results():
    # shacl-shapes.md: "9 Violations and 1 Warning, from 2 root causes"
    results = results_of(shacl.sample('2026-07', 'sample-waybill-errors.jsonld'), 'air-waybill-2026-07')
    assert shacl.counts(results) == {'Violation': 9, 'Warning': 1, 'Info': 0}
    assert len([r for r in results if not r.has_details]) == 2


@pytest.mark.parametrize('shape', ['house-waybill-2026-07', 'air-waybill-2026-07'])
def test_the_house_sample_conforms(shape):
    assert results_of(house_sample(), shape) == []


@pytest.mark.parametrize('document', [shacl.sample('2026-07', 'sample-waybill-valid.jsonld'), house_sample()])
def test_every_sample_publishes_each_logistics_object_once_and_defers_links_to_later_ones(document):
    steps = roundtrip.plan(document)
    los = {n['@id'] for n in document['@graph'] if n['@type'] in roundtrip.LOGISTICS_OBJECT_CLASSES}
    assert set(steps.order) == los
    for lo, links in steps.deferred.items():
        for _, target in links:
            assert steps.order.index(target) > steps.order.index(lo)


def test_an_empty_graph_reaches_no_target():
    assert set(shacl.focus_counts(Graph(), 'air-waybill-2026-07').values()) == {0}
    sample = Graph().parse(data=json.dumps(shacl.sample('2026-07', 'sample-waybill-valid.jsonld')), format='json-ld')
    assert shacl.focus_counts(sample, 'air-waybill-2026-07')['https://onerecord.iata.org/ns/cargo#MASTER'] == 1


@pytest.mark.parametrize('graph, error', [
    ([{'@id': 'urn:lo', '@type': 'cargo:Piece', 'cargo:x': {'@id': 'urn:e'}},
      {'@id': 'urn:e', '@type': 'cargo:Value', 'cargo:y': {'@id': 'urn:lo'}}], 'links back'),
    ([{'@id': 'urn:lo', '@type': 'cargo:Piece', 'cargo:x': {'@id': 'urn:a'}},
      {'@id': 'urn:a', '@type': 'cargo:Value', 'cargo:y': {'@id': 'urn:b'}},
      {'@id': 'urn:b', '@type': 'cargo:Value', 'cargo:y': {'@id': 'urn:a'}}], 'cycle'),
])
def test_samples_the_plan_cannot_publish_are_refused(graph, error):
    with pytest.raises(roundtrip.SampleError, match=error):
        roundtrip.plan({'@context': {}, '@graph': graph})


def test_an_unknown_class_is_refused():
    document = {'@context': {}, '@graph': [{'@id': 'urn:x', '@type': 'cargo:Unknown'}]}
    with pytest.raises(roundtrip.SampleError):
        roundtrip.plan(document)


def test_a_conformant_node_passes_the_shape_tests(tmp_path):
    with FakeNode() as node:
        code, report, output = run_suite(tmp_path, node, scope=SHAPE_TESTS)
    assert code == 0, output
    assert {e['name']: e['status'] for e in report['data_shapes']} == {
        'air-waybill-2026-07': 'passed', 'house-waybill-2026-07': 'passed'}
    assert 'Data shapes' in (tmp_path / 'report' / 'report.html').read_text()


@pytest.mark.parametrize('defect, message', [
    ('blank-nodes', 'Blank node not permitted'),
    ('drop-property', 'waybillNumber'),
    ('drop-type', 'lost the class'),
    ('drop-waybill-type', 'no longer reach the targets'),
])
def test_a_node_that_changes_the_waybill_fails(tmp_path, defect, message):
    with FakeNode(defects=frozenset({defect})) as node:
        code, report, output = run_suite(tmp_path, node, scope=SHAPE_TESTS)
    assert code == 1, output
    entry = next(e for e in report['data_shapes'] if e['name'] == 'air-waybill-2026-07')
    assert entry['status'] == 'failed'
    test = entry['tests'][0]
    assert message in test['message']
    assert bool(test['shacl_results']) == (defect in ('blank-nodes', 'drop-property'))


def test_the_corrections_apply_to_the_iata_sample_and_keep_it_conformant():
    original = json.dumps(shacl.sample('2026-07', 'sample-waybill-valid.jsonld'))
    fixed = roundtrip.corrected(shacl.sample('2026-07', 'sample-waybill-valid.jsonld'))
    for wrong, right in roundtrip.SAMPLE_CORRECTIONS.items():
        assert wrong in original and wrong not in json.dumps(fixed) and right in json.dumps(fixed)
    assert results_of(fixed, 'air-waybill-2026-07') == []
    assert 'ModeQualifier#' not in json.dumps(house_sample())
