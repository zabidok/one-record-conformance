from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from operator import attrgetter

import yaml

DEFAULT_VERSION = '2.3.0'

TESTABLE_CHECKS = frozenset({'blackbox', 'hook', 'receiver', 'tls', 'partial'})
LEVEL_ORDER = ('MUST', 'MUST NOT', 'SHOULD', 'SHOULD NOT', 'MAY')


@dataclass(frozen=True)
class Requirement:
    id: str
    level: str
    actor: str
    check: str
    quote: str
    url: str
    section: str
    status: str = 'normal'
    note: str = ''
    duplicate_of: str = ''
    item: dict = field(default_factory=dict)
    unverifiable: str = ''

    @property
    def area(self) -> str:
        return self.id.rsplit('-', 1)[0]

    @property
    def testable(self) -> bool:
        return self.status == 'normal' and self.actor != 'client' and self.check in TESTABLE_CHECKS

    @property
    def title(self) -> str:
        if self.item:
            return f"{self.item['kind']} {self.item['key']}: {self.quote}"
        return self.quote


class Catalog:
    def __init__(self, version: str, requirements: list[Requirement]):
        self.version = version
        self.requirements = requirements
        self._by_id = {r.id: r for r in requirements}

    def __getitem__(self, requirement_id: str) -> Requirement:
        return self._by_id[requirement_id]

    def __contains__(self, requirement_id: str) -> bool:
        return requirement_id in self._by_id

    def testable(self) -> list[Requirement]:
        return [r for r in self.requirements if r.testable]


def load_catalog(version: str = DEFAULT_VERSION) -> Catalog:
    folder = resources.files('onerecord_conformance') / 'requirements' / version
    reasons = folder / '_unverifiable.yaml'
    unverifiable = yaml.safe_load(reasons.read_text(encoding='utf-8')) if reasons.is_file() else {}
    requirements = []
    for entry in sorted(folder.iterdir(), key=attrgetter('name')):
        if not entry.name.endswith('.yaml') or entry.name.startswith('_'):
            continue
        for raw in yaml.safe_load(entry.read_text(encoding='utf-8')) or []:
            requirements.append(_requirement(raw, unverifiable.get(raw['id'], '')))
    unknown = set(unverifiable) - {r.id for r in requirements}
    if unknown:
        raise ValueError(f'_unverifiable.yaml names unknown requirement(s): {", ".join(sorted(unknown))}')
    return Catalog(version, requirements)


def _requirement(raw: dict, unverifiable: str) -> Requirement:
    return Requirement(
        id=raw['id'],
        level=raw['level'],
        actor=raw['actor'],
        check=raw['check'],
        quote=raw['quote'],
        url=raw['source']['url'],
        section=raw['source']['section'],
        unverifiable=unverifiable,
        status=raw.get('status', 'normal'),
        note=raw.get('note', ''),
        duplicate_of=raw.get('duplicate_of', ''),
        item=raw.get('item') or {},
    )
