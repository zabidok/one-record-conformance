from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .catalog import LEVEL_ORDER, Catalog
from .shacl import SHAPE_FILES

FAILING = ('failed', 'error')
STATUS_ORDER = ('failed', 'passed', 'skipped', 'not_tested')


class RequirementResults:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog
        self._tests: dict[str, list[dict]] = defaultdict(list)

    def add(self, requirement_id: str, nodeid: str, outcome: str, message: str, exchanges: list[dict]) -> None:
        self._tests[requirement_id].append(
            {'test': nodeid, 'outcome': outcome, 'message': message, 'exchanges': exchanges}
        )

    def has_results(self) -> bool:
        return bool(self._tests)

    def status(self, requirement_id: str) -> str:
        tests = self._tests.get(requirement_id, [])
        if not tests:
            return 'skipped' if self.catalog[requirement_id].unverifiable else 'not_tested'
        outcomes = {t['outcome'] for t in tests}
        if outcomes & set(FAILING):
            return 'failed'
        if 'passed' in outcomes:
            return 'passed'
        return 'skipped'

    def tests(self, requirement_id: str) -> list[dict]:
        return self._tests.get(requirement_id, [])

    def summary(self) -> dict:
        by_level = {level: {s: 0 for s in STATUS_ORDER} | {'total': 0} for level in LEVEL_ORDER}
        by_area: dict[str, dict] = {}
        for requirement in self.catalog.testable():
            status = self.status(requirement.id)
            by_level[requirement.level][status] += 1
            by_level[requirement.level]['total'] += 1
            area = by_area.setdefault(requirement.area, {s: 0 for s in STATUS_ORDER} | {'total': 0})
            area[status] += 1
            area['total'] += 1
        return {'by_level': by_level, 'by_area': by_area}


class ShapeResults:
    """Tests against the IATA Data Orchestration shapes: outside the API catalog and its coverage counts."""

    def __init__(self):
        self._tests: dict[str, list[dict]] = defaultdict(list)

    def add(self, shape: str, nodeid: str, outcome: str, message: str, exchanges: list[dict], results: list[dict]) -> None:
        self._tests[shape].append(
            {'test': nodeid, 'outcome': outcome, 'message': message, 'exchanges': exchanges, 'shacl_results': results}
        )

    def has_results(self) -> bool:
        return bool(self._tests)

    def statuses(self) -> dict[str, str]:
        result = {}
        for shape, tests in self._tests.items():
            outcomes = {t['outcome'] for t in tests}
            result[shape] = 'failed' if outcomes & set(FAILING) else 'passed' if 'passed' in outcomes else 'skipped'
        return result

    def as_list(self) -> list[dict]:
        statuses = self.statuses()
        return [
            SHAPE_FILES[shape].as_dict() | {'status': statuses[shape], 'tests': tests}
            for shape, tests in sorted(self._tests.items())
        ]


def write_report(results: RequirementResults, shapes: ShapeResults, directory: Path, node_config, profile: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    data = {
        'generated': generated,
        'node': node_config.base_url if node_config else None,
        'api_version': node_config.api_version if node_config else None,
        'catalog_version': results.catalog.version,
        'profile': profile,
        'summary': results.summary(),
        'requirements': [
            {
                'id': r.id,
                'level': r.level,
                'status': results.status(r.id),
                'quote': r.quote,
                'item': r.item,
                'reason': r.unverifiable,
                'url': r.url,
                'tests': results.tests(r.id),
            }
            for r in results.catalog.testable()
        ],
        'data_shapes': shapes.as_list(),
    }
    (directory / 'report.json').write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
    (directory / 'report.html').write_text(_html(data), encoding='utf-8')


def _html(data: dict) -> str:
    e = html.escape
    out = [
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<title>ONE Record conformance: {e(str(data["node"]))}</title>',
        f'<style>{STYLE}</style></head><body>',
        '<h1>ONE Record conformance report</h1>',
        '<dl class="meta">',
        f'<dt>Node</dt><dd>{e(str(data["node"]))}</dd>',
        f'<dt>API version</dt><dd>{e(str(data["api_version"]))}</dd>',
        f'<dt>Requirement catalog</dt><dd>{e(data["catalog_version"])}</dd>',
        f'<dt>Profile</dt><dd>{e(data["profile"])}</dd>',
        f'<dt>Generated</dt><dd>{e(data["generated"])}</dd>',
        '</dl>',
        '<h2>Summary</h2>',
        _count_table('Level', data['summary']['by_level']),
        '<h2>By area</h2>',
        _count_table('Area', data['summary']['by_area']),
    ]
    groups = {s: [r for r in data['requirements'] if r['status'] == s] for s in STATUS_ORDER}
    titles = {'failed': 'Failed', 'passed': 'Passed', 'skipped': 'Skipped', 'not_tested': 'Not tested yet'}
    for status in STATUS_ORDER:
        rows = groups[status]
        opened = ' open' if status == 'failed' else ''
        out.append(f'<details{opened}><summary><h2>{titles[status]} ({len(rows)})</h2></summary>')
        for r in rows:
            out.append(_requirement_html(r))
        out.append('</details>')
    if data['data_shapes']:
        out.append('<details open><summary><h2>Data shapes (IATA Data Orchestration)</h2></summary>')
        out.append('<p>Round trips of sample waybills validated with the IATA SHACL shapes. '
                   'They are not requirements of the API specification and are not counted above.</p>')
        for entry in data['data_shapes']:
            out.append(_shape_html(entry))
        out.append('</details>')
    out.append('</body></html>')
    return '\n'.join(out)


def _count_table(label: str, counts: dict) -> str:
    e = html.escape
    rows = [f'<table><thead><tr><th>{e(label)}</th><th>Passed</th><th>Failed</th><th>Skipped</th>'
            '<th>Not tested</th><th>Total</th></tr></thead><tbody>']
    for name, c in counts.items():
        if not c['total']:
            continue
        rows.append(f'<tr><td>{e(name)}</td><td>{c["passed"]}</td><td class="bad">{c["failed"] or ""}</td>'
                    f'<td>{c["skipped"]}</td><td>{c["not_tested"]}</td><td>{c["total"]}</td></tr>')
    rows.append('</tbody></table>')
    return ''.join(rows)


def _shape_html(entry: dict) -> str:
    e = html.escape
    parts = [
        f'<section class="req {e(entry["status"])}">',
        f'<h3><a href="{e(entry["url"])}">{e(entry["name"])}</a> <span class="level">{e(entry["version"])}</span></h3>',
        f'<blockquote>{e(entry["title"])}</blockquote>',
    ]
    for test in entry['tests']:
        parts.append(_test_html(test))
        if test['shacl_results']:
            parts.append('<table><thead><tr><th>Severity</th><th>Focus</th><th>Path</th><th>Message</th></tr></thead><tbody>')
            for r in test['shacl_results']:
                parts.append(f'<tr><td>{e(r["severity"])}</td><td>{e(r["focus"])}</td><td>{e(r["path"])}</td>'
                             f'<td>{e(r["message"])}</td></tr>')
            parts.append('</tbody></table>')
    parts.append('</section>')
    return '\n'.join(parts)


def _requirement_html(r: dict) -> str:
    e = html.escape
    item = f' <code>{e(r["item"]["kind"])} {e(r["item"]["key"])}</code>' if r['item'] else ''
    parts = [
        f'<section class="req {e(r["status"])}">',
        f'<h3><a href="{e(r["url"])}">{e(r["id"])}</a> <span class="level">{e(r["level"])}</span>{item}</h3>',
        f'<blockquote>{e(r["quote"])}</blockquote>',
    ]
    if r['reason']:
        parts.append(f'<p>Cannot be checked from outside: {e(r["reason"])}</p>')
    for test in r['tests']:
        parts.append(_test_html(test))
    parts.append('</section>')
    return '\n'.join(parts)


def _test_html(test: dict) -> str:
    e = html.escape
    parts = [f'<p class="test"><code>{e(test["test"])}</code>: {e(test["outcome"])}</p>']
    if test['message']:
        parts.append(f'<pre class="message">{e(test["message"])}</pre>')
    if test['outcome'] in FAILING:
        for x in test['exchanges']:
            request_headers = '\n'.join(f'{k}: {v}' for k, v in x['request_headers'].items())
            response_headers = '\n'.join(f'{k}: {v}' for k, v in x['response_headers'])
            parts.append(
                '<pre class="exchange">'
                f'{e(x["method"])} {e(x["url"])}\n{e(request_headers)}\n\n{e(x["request_body"])}'
                f'\n\n← {x["status"]}\n{e(response_headers)}\n\n{e(x["response_body"])}</pre>'
            )
    return '\n'.join(parts)


STYLE = """
body{font-family:system-ui,sans-serif;max-width:72rem;margin:2rem auto;padding:0 1rem;line-height:1.45;color:#1b1f24}
h1{font-size:1.6rem}h2{font-size:1.2rem;display:inline}h3{font-size:1rem;margin:.2rem 0}
dl.meta{display:grid;grid-template-columns:max-content 1fr;gap:.2rem 1rem}dt{font-weight:600}dd{margin:0}
table{border-collapse:collapse;margin:.6rem 0 1.4rem}th,td{border:1px solid #d0d7de;padding:.25rem .6rem;text-align:right}
th:first-child,td:first-child{text-align:left}td.bad{color:#b42318;font-weight:600}
details{margin:1rem 0}summary{cursor:pointer}
section.req{border-left:4px solid #d0d7de;padding:.3rem .8rem;margin:.8rem 0}
section.failed{border-color:#b42318}section.passed{border-color:#1a7f37}section.skipped{border-color:#9a6700}
.level{font-size:.8rem;background:#eaeef2;border-radius:4px;padding:0 .3rem}
blockquote{margin:.3rem 0;color:#57606a}
pre{background:#f6f8fa;padding:.6rem;overflow:auto;font-size:.8rem;white-space:pre-wrap;word-break:break-word}
@media (prefers-color-scheme:dark){body{background:#0d1117;color:#e6edf3}th,td{border-color:#30363d}
pre{background:#161b22}.level{background:#30363d}blockquote{color:#8b949e}}
"""
