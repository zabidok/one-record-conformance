import json
import re
import sys
from pathlib import Path

KEYWORDS = re.compile(r'\b(MUST NOT|MUST|REQUIRED|SHALL NOT|SHALL|SHOULD NOT|SHOULD|NOT RECOMMENDED|RECOMMENDED|MAY|OPTIONAL)\b')
LEVEL = {
    'MUST': 'MUST', 'MUST NOT': 'MUST NOT', 'REQUIRED': 'MUST', 'SHALL': 'MUST', 'SHALL NOT': 'MUST NOT',
    'SHOULD': 'SHOULD', 'SHOULD NOT': 'SHOULD NOT', 'RECOMMENDED': 'SHOULD', 'NOT RECOMMENDED': 'SHOULD NOT',
    'MAY': 'MAY', 'OPTIONAL': 'MAY',
}
RANK = ['MUST NOT', 'MUST', 'SHOULD NOT', 'SHOULD', 'MAY']


def slug(text):
    text = re.sub(r'<[^>]+>', '', text).strip().lower()
    text = re.sub(r'[^\w\s-]', '', text)
    return re.sub(r'[\s]+', '-', text)


def blocks(lines):
    buf, start, fence = [], None, False
    for no, line in enumerate(lines, 1):
        if line.lstrip().startswith('```'):
            fence = not fence
            if buf:
                yield start, buf
                buf = []
            continue
        if fence:
            continue
        stripped = line.strip()
        new_item = re.match(r'^([-*+]|\d+\.)\s', stripped) or stripped.startswith('|') or stripped.startswith('#')
        if not stripped or new_item:
            if buf:
                yield start, buf
            buf, start = [], None
            if not stripped:
                continue
        if start is None:
            start = no
        buf.append(stripped)
    if buf:
        yield start, buf


def sentences(text):
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z`\[(])', text)
    return [p.strip() for p in parts if p.strip()]


def extract(path, rel):
    lines = path.read_text(encoding='utf-8').splitlines()
    heads = {}
    out = []
    pending = None
    seen = {}
    anchor = ''
    for start, buf in blocks(lines):
        first = buf[0]
        if first.startswith('|'):
            if pending is not None:
                cells = [c.strip() for c in first.strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', c) for c in cells if c):
                    if pending.get('_header') is None:
                        pending['_header'] = cells
                    else:
                        pending.setdefault('items', []).append({'key': re.sub(r'[*`]', '', cells[0]).replace('(optional)', '').strip(), 'text': ' | '.join(cells[1:]), 'line': start})
            elif KEYWORDS.search(first):
                kws = KEYWORDS.findall(first)
                out.append({'file': rel, 'line': start, 'section': ' > '.join(heads[d] for d in sorted(heads)),
                            'anchor': anchor, 'level': sorted({LEVEL[k] for k in kws}, key=RANK.index)[0],
                            'quote': first})
            continue
        if pending is not None and not first.startswith('|'):
            pending.pop('_header', None)
            pending = None
        m = re.match(r'^(#+)\s+(.*)$', first)
        if m:
            depth = len(m.group(1))
            heads = {d: h for d, h in heads.items() if d < depth}
            heads[depth] = m.group(2).strip()
            base = slug(heads[depth])
            n = seen.get(base, 0)
            seen[base] = n + 1
            anchor = base if n == 0 else f'{base}_{n}'
            continue
        text = ' '.join(buf)
        text = re.sub(r'^!!!\s*\w+\s*', '', text)
        for s in sentences(text):
            kws = KEYWORDS.findall(s)
            if not kws:
                continue
            levels = sorted({LEVEL[k] for k in kws}, key=RANK.index)
            out.append({
                'file': rel,
                'line': start,
                'section': ' > '.join(heads[d] for d in sorted(heads)),
                'anchor': anchor,
                'level': levels[0],
                'quote': s,
            })
            if s.rstrip().endswith(':') or re.search(r'following .*MUST be (present|supported)', s):
                pending = out[-1]
    return out


root = Path(sys.argv[1])
result = []
for p in sorted(root.rglob('*.md')):
    result += extract(p, str(p.relative_to(root)))
seen = {}
for r in result:
    r.pop('_header', None)
    loc = (r['file'], r['line'])
    seen[loc] = seen.get(loc, 0) + 1
    r['key'] = f"{r['file'].replace('.md', '').split('/')[-1]}:{r['line']}:{seen[loc]}"
json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
