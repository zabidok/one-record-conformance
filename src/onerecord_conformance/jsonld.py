from __future__ import annotations

from rdflib import RDF, Graph, Literal, Namespace, URIRef

API = Namespace('https://onerecord.iata.org/ns/api#')
CARGO = Namespace('https://onerecord.iata.org/ns/cargo#')


class JsonLdError(Exception):
    pass


def parse(body: bytes | str, base: str | None = None) -> Graph:
    graph = Graph()
    try:
        graph.parse(data=body, format='json-ld', base=base)
    except Exception as error:
        raise JsonLdError(f'response body is not valid JSON-LD: {error}') from error
    return graph


def subjects_of_type(graph: Graph, rdf_type: URIRef) -> list:
    return list(graph.subjects(RDF.type, rdf_type))


def values(graph: Graph, subject, predicate: URIRef) -> list[str]:
    result = []
    for value in graph.objects(subject, predicate):
        result.append(str(value.toPython()) if isinstance(value, Literal) else str(value))
    return result


def server_information_values(response, predicate: URIRef) -> list[str]:
    graph = parse(response.body, base=str(response.raw.request.url))
    subjects = subjects_of_type(graph, API.ServerInformation)
    assert subjects, f'{response!r}: the body has no node of type api:ServerInformation'
    return values(graph, subjects[0], predicate)
