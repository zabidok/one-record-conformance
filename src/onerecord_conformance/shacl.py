"""SHACL validation against the IATA Data Orchestration shapes packaged with the suite."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from importlib import resources

from pyshacl import validate
from rdflib import OWL, RDF, Graph, Namespace

SH = Namespace('http://www.w3.org/ns/shacl#')
IATA_COMMIT = '16def29fdcc6f0e4bb9b4480282c4eb15f9252b6'
SHAPES_URL = f'https://github.com/IATA-Cargo/ONE-Record/blob/{IATA_COMMIT}/working_draft/Data-Orchestration/SHACL-Shapes'
SEVERITY_ORDER = ('Violation', 'Warning', 'Info')


@dataclass(frozen=True)
class ShapeFile:
    name: str
    release: str
    title: str

    @property
    def file(self) -> str:
        return f'{self.name}.ttl'

    @property
    def url(self) -> str:
        return f'{SHAPES_URL}/{self.file}'

    def as_dict(self) -> dict:
        return {'name': self.name, 'title': self.title, 'version': shape_version(self.name), 'url': self.url}


SHAPE_FILES = {
    shape.name: shape
    for shape in (
        ShapeFile('air-waybill-2026-07', '2026-07', 'Waybill shape: master and direct air waybills (XFWB 5.00 / FWB)'),
        ShapeFile('house-waybill-2026-07', '2026-07', 'House Waybill shape: house waybills and their master (XFZB 4.00, XFHL 3.00 / FHL)'),
    )
}


@dataclass(frozen=True)
class ShaclResult:
    severity: str
    focus: str
    path: str
    message: str
    has_details: bool

    def as_dict(self) -> dict:
        return {'severity': self.severity, 'focus': self.focus, 'path': self.path, 'message': self.message}

    def __str__(self) -> str:
        return f'{self.severity}: {self.focus} {self.path}: {self.message}'


@cache
def _shape_text(name: str) -> str:
    shape = SHAPE_FILES[name]
    return resources.files('onerecord_conformance').joinpath('shapes', shape.release, shape.file).read_text(encoding='utf-8')


def shapes_graph(name: str) -> Graph:
    return Graph().parse(data=_shape_text(name), format='turtle')


@cache
def shape_version(name: str) -> str:
    graph = shapes_graph(name)
    versions = [str(v) for ontology in graph.subjects(RDF.type, OWL.Ontology) for v in graph.objects(ontology, OWL.versionInfo)]
    return versions[0] if versions else ''


def sample(release: str, file: str) -> dict:
    return json.loads(resources.files('onerecord_conformance').joinpath('shapes', release, file).read_text(encoding='utf-8'))


def check(data: Graph, name: str) -> list[ShaclResult]:
    """Validate without inference, as IATA prescribes, and return every result, nested details included."""
    _, report, _ = validate(data, shacl_graph=shapes_graph(name), inference='none', allow_warnings=False)
    results = []
    for result in set(report.subjects(RDF.type, SH.ValidationResult)):
        severity = report.value(result, SH.resultSeverity)
        path = report.value(result, SH.resultPath)
        results.append(ShaclResult(
            severity=str(severity).rsplit('#', 1)[-1] if severity else '',
            focus=_term(report, report.value(result, SH.focusNode)),
            path=_term(report, path),
            message=str(report.value(result, SH.resultMessage) or ''),
            has_details=(result, SH.detail, None) in report,
        ))
    return sorted(results, key=lambda r: (_severity_rank(r.severity), r.focus, r.path, r.message))


def focus_counts(data: Graph, name: str) -> dict[str, int]:
    """How many statements of the data point at each sh:targetNode of the shape (cargo:MASTER, cargo:HOUSE, ...).

    The shapes reach a waybill only through these target nodes, so a graph without them conforms vacuously.
    """
    targets = set(shapes_graph(name).objects(None, SH.targetNode))
    return {str(t): len(list(data.subject_predicates(t))) for t in sorted(targets)}


def counts(results: list[ShaclResult]) -> dict[str, int]:
    return {severity: sum(1 for r in results if r.severity == severity) for severity in SEVERITY_ORDER}


def describe(results: list[ShaclResult]) -> str:
    """The count by severity and the root causes: the results that carry no nested details."""
    summary = ', '.join(f'{n} {s}' for s, n in counts(results).items() if n)
    return '\n'.join([f'{summary}; root causes:'] + [f'  {r}' for r in results if not r.has_details])


def _severity_rank(severity: str) -> int:
    return SEVERITY_ORDER.index(severity) if severity in SEVERITY_ORDER else len(SEVERITY_ORDER)


def _term(graph: Graph, term) -> str:
    if term is None:
        return ''
    if (term, None, None) in graph and graph.value(term, SH.inversePath) is not None:
        return f'^{graph.value(term, SH.inversePath)}'
    return str(term)
