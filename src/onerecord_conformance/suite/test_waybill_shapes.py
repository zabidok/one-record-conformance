"""Round trip of waybills through the node, validated with the IATA Data Orchestration shapes.

The samples conform to their shapes without a single result, so any result after the round trip
is a change the node made to the data: a lost property, a changed datatype or code-list IRI,
an embedded object served without its @id.
"""
import json
from importlib import resources

import pytest

from onerecord_conformance import shape, shacl
from onerecord_conformance.roundtrip import corrected, lost_types, publish_sample, read_back
from rdflib import Graph


def _house_sample() -> dict:
    return json.loads(resources.files('onerecord_conformance').joinpath('fixtures', 'sample-house-waybill.jsonld')
                      .read_text(encoding='utf-8'))


def _round_trip(node, request, document: dict, shape_name: str) -> None:
    document = corrected(document)
    published = publish_sample(node, document)
    data = read_back(node, published)
    lost = lost_types(data, published)
    if lost:
        pytest.fail('the node lost the class of published objects, so the shape cannot reach them: ' + '; '.join(lost),
                    pytrace=False)
    expected = shacl.focus_counts(Graph().parse(data=json.dumps(document), format='json-ld'), shape_name)
    actual = shacl.focus_counts(data, shape_name)
    if actual != expected:
        pytest.fail(f'the waybills read back no longer reach the targets of {shape_name}: expected {expected}, got {actual}',
                    pytrace=False)
    results = shacl.check(data, shape_name)
    request.node.user_properties.append(('shacl_results', [r.as_dict() for r in results]))
    if results:
        pytest.fail(f'the waybill read back from the node does not conform to {shape_name}: {shacl.describe(results)}',
                    pytrace=False)


@shape('air-waybill-2026-07')
def test_air_waybill_sample_conforms_after_the_round_trip(node, request):
    _round_trip(node, request, shacl.sample('2026-07', 'sample-waybill-valid.jsonld'), 'air-waybill-2026-07')


@shape('house-waybill-2026-07')
def test_house_waybill_sample_conforms_after_the_round_trip(node, request):
    _round_trip(node, request, _house_sample(), 'house-waybill-2026-07')
