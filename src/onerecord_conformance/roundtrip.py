"""Publish a sample JSON-LD document as logistics objects on a node and read it back as one graph."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import pytest
from rdflib import RDF, Graph, URIRef

from .client import NodeClient
from .flows import apply_change, change, graph, latest_revision, operation, publish

CARGO_PREFIX = 'cargo:'

# Classes of the samples that inherit from cargo:LogisticsObject in the cargo ontology: each is published
# on its own. Every other class of the samples is embedded in the object that refers to it.
LOGISTICS_OBJECT_CLASSES = frozenset({
    'cargo:Booking', 'cargo:Carrier', 'cargo:Company', 'cargo:Location', 'cargo:Piece', 'cargo:Product',
    'cargo:SecurityDeclaration', 'cargo:Shipment', 'cargo:TransportMovement', 'cargo:Waybill',
})
EMBEDDED_CLASSES = frozenset({
    'cargo:ActivitySequence', 'cargo:Address', 'cargo:CurrencyValue', 'cargo:LineItemPackage',
    'cargo:MovementTime', 'cargo:Party', 'cargo:RegulatedEntity', 'cargo:Value', 'cargo:WaybillLineItem',
})


# Values of the IATA sample that the cargo ontology does not allow, with the value it does. The shapes do not
# reach them, so the sample conforms either way, but a node that validates against the ontology refuses them.
SAMPLE_CORRECTIONS = {
    # cargo:modeQualifier ranges over the cargo:ModeQualifier enumeration, not a code list
    'https://onerecord.iata.org/ns/code-lists/ModeQualifier#MAIN': 'https://onerecord.iata.org/ns/cargo#MAIN_CARRIAGE',
}


def corrected(value):
    if isinstance(value, list):
        return [corrected(v) for v in value]
    if isinstance(value, dict):
        if set(value) == {'@id'}:
            return {'@id': SAMPLE_CORRECTIONS.get(value['@id'], value['@id'])}
        return {k: corrected(v) for k, v in value.items()}
    return value


class SampleError(ValueError):
    pass


@dataclass
class Plan:
    """The order to publish the logistics objects of a sample in, and their bodies.

    `deferred` holds, per logistics object, the links to objects published after it: they close
    the cycles of the sample (a waybill and its shipment link each other) and are added by a change.
    """
    context: dict
    order: list[str] = field(default_factory=list)
    bodies: dict[str, dict] = field(default_factory=dict)
    deferred: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    types: dict[str, str] = field(default_factory=dict)


def plan(document: dict) -> Plan:
    nodes = {n['@id']: n for n in document['@graph']}
    for node in nodes.values():
        if node['@type'] not in LOGISTICS_OBJECT_CLASSES | EMBEDDED_CLASSES:
            raise SampleError(f'{node["@id"]}: class {node["@type"]} is neither a logistics object nor an embedded class')
    result = Plan(context=document['@context'], types={i: n['@type'] for i, n in nodes.items()})
    los = [i for i, n in nodes.items() if n['@type'] in LOGISTICS_OBJECT_CLASSES]
    waybills_first = sorted(los, key=lambda i: nodes[i]['@type'] != 'cargo:Waybill')
    visiting: set[str] = set()

    def visit(lo: str) -> None:
        if lo in result.bodies or lo in visiting:
            return
        visiting.add(lo)
        for target, embedded in _links(nodes, nodes[lo], set()):
            if target in visiting and embedded:
                raise SampleError(f'{lo}: an embedded object links back to {target}, which is not published yet')
            visit(target)
        visiting.discard(lo)
        body, deferred = _body(nodes, nodes[lo], set(result.bodies))
        result.order.append(lo)
        result.bodies[lo] = body
        if deferred:
            result.deferred[lo] = deferred

    for lo in waybills_first:
        visit(lo)
    return result


def _links(nodes: dict, node: dict, seen: set[str]):
    """The logistics objects a node refers to, directly or through the objects embedded in it."""
    for key, value in node.items():
        if key.startswith('@'):
            continue
        for item in value if isinstance(value, list) else [value]:
            target = item.get('@id') if isinstance(item, dict) else None
            if target not in nodes:
                continue
            if nodes[target]['@type'] in LOGISTICS_OBJECT_CLASSES:
                yield target, bool(seen)
            elif target not in seen:
                yield from _links(nodes, nodes[target], seen | {target})


def _body(nodes: dict, lo: dict, published: set[str]) -> tuple[dict, list[tuple[str, str]]]:
    deferred: list[tuple[str, str]] = []

    def embed(node: dict, path: tuple[str, ...]) -> dict:
        out = {'@type': node['@type']}
        for key, value in node.items():
            if key.startswith('@'):
                continue
            items = []
            for item in value if isinstance(value, list) else [value]:
                target = item.get('@id') if isinstance(item, dict) else None
                if target in nodes and nodes[target]['@type'] in EMBEDDED_CLASSES:
                    if target in path:
                        raise SampleError(f'{target}: embedded objects refer to each other in a cycle')
                    items.append(embed(nodes[target], path + (target,)))
                elif target in nodes and target not in published:
                    if path:
                        raise SampleError(f'{path[-1]}: refers to {target}, which is not published yet')
                    deferred.append((key, target))
                else:
                    items.append(copy.deepcopy(item))
            if items:
                out[key] = items if isinstance(value, list) else items[0]
        return out

    return embed(lo, ()), deferred


@dataclass
class Published:
    uris: dict[str, str]
    types: dict[str, str] = field(default_factory=dict)

    def uri(self, sample_id: str) -> str:
        return self.uris[sample_id]


def publish_sample(node: NodeClient, document: dict) -> Published:
    """Publish every logistics object of the sample, then add the links that close its cycles."""
    steps = plan(document)
    uris: dict[str, str] = {}
    for lo in steps.order:
        body = {'@context': steps.context} | _resolve(steps.bodies[lo], uris)
        uris[lo] = publish(node, body)
    for lo, links in steps.deferred.items():
        operations = [
            operation('ADD', uris[lo], _expand(steps.context, key), _expand(steps.context, steps.types[target]), uris[target])
            for key, target in links
        ]
        apply_change(node, uris[lo], change(uris[lo], latest_revision(node, uris[lo]), operations,
                                             'conformance: links of the sample waybill'))
    return Published(uris, {lo: _expand(steps.context, steps.types[lo]) for lo in steps.order})


def lost_types(data: Graph, published: Published) -> list[str]:
    """The published objects that the read-back graph no longer gives their class."""
    return [
        f'{uri} is not a {published.types[lo]}'
        for lo, uri in published.uris.items()
        if (URIRef(uri), RDF.type, URIRef(published.types[lo])) not in data
    ]


def read_back(node: NodeClient, published: Published) -> Graph:
    """GET every published logistics object and merge the responses into one graph."""
    merged = Graph()
    for uri in published.uris.values():
        response = node.get(uri)
        if response.status != 200:
            pytest.fail(f'GET {uri} answered {response.status}; the published sample cannot be read back', pytrace=False)
        merged += graph(response)
    return merged


def _resolve(value, uris: dict[str, str]):
    if isinstance(value, list):
        return [_resolve(v, uris) for v in value]
    if isinstance(value, dict):
        if set(value) == {'@id'} and value['@id'] in uris:
            return {'@id': uris[value['@id']]}
        return {k: _resolve(v, uris) for k, v in value.items()}
    return value


def _expand(context: dict, compact: str) -> str:
    prefix, _, local = compact.partition(':')
    if prefix in context and not local.startswith('//'):
        return context[prefix] + local
    return compact
