<p align="center">
  <img src="docs/logo.svg" alt="ONE Record conformance" width="640">
</p>

# ONE Record conformance

An open, implementation-independent conformance test suite for the
[IATA ONE Record API](https://iata-cargo.github.io/ONE-Record/). It checks a
ONE Record node over HTTP against the specification itself: every test is tied
to a numbered requirement of the specification, and the report quotes that
requirement and links to its line.

```sh
pip install git+https://github.com/zabidok/one-record-conformance
one-record-conformance run node.yaml
```

Contents: [The problem](#the-problem) · [How this suite works](#how-this-suite-works) · [Comparison with other suites](#comparison-with-other-suites) · [Status](#status) · [Installation](#installation) · [Configuring the node under test](#configuring-the-node-under-test) · [Running](#running) · [Reading the report](#reading-the-report) · [Data shapes](#data-shapes) · [Writing a test](#writing-a-test) · [Developing the suite](#developing-the-suite) · [Repository layout](#repository-layout) · [Requirement catalog](#requirement-catalog) · [Regenerating the catalog](#regenerating-the-catalog) · [Next in the harness](#next-in-the-harness) · [Attribution](#attribution)

## The problem

ONE Record works only if independently built nodes behave the same way: a
forwarder's node must be able to read, change and subscribe to an airline's
logistics objects without either side knowing what software the other runs. The
API specification is what they have in common, so "conformant" should mean
"does what the specification requires".

The suites that exist today do not measure that:

- **They start from an implementation, not from the specification.** A suite
  written next to one server checks what that server does. Where the server
  deviates, the suite deviates with it, and every other node fails for being
  right. NE:ONE Compliance, for example, requires every JSON-LD response to carry
  exactly `Content-Type: application/ld+json;charset=UTF-8`, while API 2.3.0
  requires the server to state the selected version in that header
  (`application/ld+json; version=2.3.0`); a node that follows the specification
  fails each test that checks response headers before the test reaches what it
  is meant to check.
- **Nobody can say what they cover.** Their checks are named after requests
  ("Create a Piece", "Status code is 201"), not after requirements, so there is no
  way to tell which MUSTs of the specification are checked, which are checked
  only partly, and which are not checked at all. Reading their sources against the
  specification shows that a large share of the testable requirements is checked
  by neither suite; [COVERAGE.md](COVERAGE.md) has the numbers per area and the
  full list.
- **They lag behind the specification.** The IATA unit-test collection published
  with API 2.3.0 still sends `version=2.0.0-dev` in every request, so a server that
  supports only 2.3.0 answers `415` to all of it
  ([IATA-Cargo/ONE-Record#472](https://github.com/IATA-Cargo/ONE-Record/issues/472)).
- **They settle ambiguities silently.** Where the specification is unclear or
  contradicts itself, a suite picks a reading and fails nodes that picked the
  other one, and the question never reaches the authors of the specification.

## How this suite works

1. **Catalog first.** Every sentence of the API specification that contains an
   RFC 2119 keyword (MUST, SHOULD, MAY, …) becomes a catalog entry with an id, the
   verbatim quote, the specification commit and a link to the line. Tables of
   required headers and status codes are split into one entry per row. Sentences
   that carry a keyword but are not requirements are listed with the reason, so
   nothing is dropped silently.
2. **Each entry is classified**: who it binds (server, client, publisher,
   subscriber) and whether a black-box test can observe it at all.
3. **Tests name the entries they check.** A test without a requirement id is
   refused, so coverage is a fact of the code, not an estimate.
4. **The report is per requirement**: passed, failed, skipped (with the reason) or
   not tested, with the HTTP exchanges of every test.
5. **Disputed requirements are not decided by a test.** They are marked
   `disputed` with the explanation, raised as an issue against the specification,
   skipped with that reason and left out of the pass rate.

Principles:

- **The specification is the reference, not an implementation.** Nothing here is
  derived from the behaviour of a particular node.
- **Black-box only.** The suite talks to a node over HTTP. Steps that the API does
  not expose (for example, the data holder accepting an action request in its own
  backend) are skipped with the reason until the harness has hooks for them.
- **Any node, one file.** The node under test is described by one YAML file: its
  URL and the credentials of a data holder. The suite publishes the data it needs
  itself.
- **Data shapes are checked too, and reported apart.** Besides the API, the suite
  validates waybills read back from the node with the SHACL shapes IATA publishes
  for them; these tests cite the shape file instead of a requirement.

## Comparison with other suites

| | [IATA ONE Record API Unit Tests](https://github.com/IATA-Cargo/ONE-Record/tree/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/Tools/assets/unit-tests) | [NE:ONE Compliance](https://git.openlogisticsfoundation.org/wg-digitalaircargo/ne-one) | [lambda-twelve compliance collection](https://github.com/lambda-twelve/one-record/tree/main/tests/Compliance) | This suite |
|---|---|---|---|---|
| What it is | Postman collection published with the specification | Java test suite of the [NE:ONE](https://git.openlogisticsfoundation.org/wg-digitalaircargo/ne-one) server (`test/one-record-compliance-it`, also released as a standalone jar) | newman collection generated in the repository of the [lambda-twelve/one-record](https://github.com/lambda-twelve/one-record) PHP package | Python package with a CLI |
| Starts from | the requests of the API examples | the behaviour of NE:ONE | IATA's request set, with assertions taken from the specification's MUST tables | a catalog of every normative sentence of the specification |
| A check is tied to | a request and an assertion name | a JUnit test name | a request and an assertion name | a requirement id, its quote and the line of the specification |
| Coverage of the specification | not stated | not stated | listed by endpoint in the package's own coverage page | reported per requirement, including the ones not tested |
| Unclear or contradictory spots of the specification | decided implicitly | decided implicitly, as NE:ONE behaves | decided implicitly | marked `disputed`, explained, skipped and raised with IATA |
| Built to run against | any node | any node, with a Keycloak set up with the suite's realms and users | the package's own server in its CI; other nodes through newman variables | any node: one YAML file with the URL and a data holder's credentials |
| Data checks | none | its own shapes for response bodies | none (its separate interop suite compares answers with NE:ONE as RDF) | IATA's SHACL shapes for air and house waybills, after a round trip through the node |
| Result | pass/fail per assertion | JUnit report | pass/fail per assertion | HTML and JSON report per requirement, with every HTTP request and response |

How much of the specification the IATA and NE:ONE suites check, area by area, is
in [COVERAGE.md](COVERAGE.md), generated by `tools/build.py` from their sources
(test names, handlers, response templates) at the commits it names, not measured
by running them. It also lists the requirements the existing suites check
contrary to the specification and every requirement neither of them checks. The
coverage of this suite is in the summary at the top of `report.html` after any
run: per level and per area, how many requirements passed, failed, were skipped
or have no test yet.

## Status

Stages 2–4 of 6: **test harness and tests**. The catalog is a draft. Every
testable requirement has a test or a stated reason why none can decide it.

| Stage | What | State |
|---|---|---|
| 1 | Requirement catalog for API 2.3.0, coverage of the IATA and NE:ONE suites | draft |
| 2 | Test harness: HTTP client, node configuration, requirement markers, coverage report, SHACL layer, notification receiver | done, SHACL covers the IATA waybill shapes |
| 3 | Tests for requirements no existing suite checks | done for black-box requirements |
| 4 | Remaining coverage of the `core` profile | in progress |
| 5 | Runs against several ONE Record nodes, public report of deviations, issues against the specification | planned |
| 6 | Proposal of the suite to the IATA ONE Record task force | planned |

The coverage marks of the existing suites were read from their sources, not
measured by running them; stage 5 confirms them by runs.

## Installation

Python 3.10 or newer. The suite is a pip package with one command,
`one-record-conformance`.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install git+https://github.com/zabidok/one-record-conformance
one-record-conformance --version
```

A specific release: `pip install git+https://github.com/zabidok/one-record-conformance@v0.3.0`.
From a clone, for working on the suite: `pip install -e .`.

## Configuring the node under test

One YAML file describes the node. [`examples/node.example.yaml`](examples/node.example.yaml)
lists every key with a comment. The smallest one:

```yaml
base_url: https://one-record.example.com
auth:
  type: bearer
  token: ${ONE_RECORD_TOKEN}
```

`${NAME}` is replaced with the environment variable `NAME`, and the run refuses
to start if it is not set, so secrets stay out of the file.

| Key | Required | Meaning |
|---|---|---|
| `base_url` | yes | where the node serves its API: `GET <base_url>/` must return the `ServerInformation` |
| `auth` | no, `none` by default | how the suite authenticates as the data holder (below) |
| `organization` | no, the node's `api:hasDataHolder` | the Organization URI the `auth` token was issued for; the subscription tests subscribe for it. Set it when the token belongs to a partner of the node rather than to its data holder: a node lets a client subscribe only for its own organization |
| `other_auth` | no | credentials of a second organization that has **not** been granted access to what the suite publishes; the tests of the `403` requirements use it and are skipped without it |
| `other_organization` | no | the Organization URI that `other_auth` acts for; the holder delegates read and change access to it for each test that needs a change request still pending (a holder's own requests may be accepted at once); those tests are skipped without it |
| `third_auth`, `third_organization` | no | a third organization without access, for the test of a delegation passed on; skipped without them |
| `receiver` | no | the suite serves the notification endpoint of `other_organization` and checks what the node sends to it (below); those tests are skipped without it |
| `tokens` | no | JSON Web Tokens of an issuer the node trusts, `valid` and broken ones (below); the token tests are skipped without them |
| `api_version` | no, `2.3.0` | the version to request in `Accept` and to expect in `Content-Type` |
| `timeout` | no, `30` | seconds per HTTP request |
| `verify_tls` | no, `true` | verify the node's TLS certificate |

`auth` and `other_auth` take one of three forms:

```yaml
auth:
  type: none

auth:
  type: bearer
  token: ${ONE_RECORD_TOKEN}

auth:
  type: client_credentials          # the suite fetches and renews the token itself
  token_url: https://auth.example.com/realms/one-record/protocol/openid-connect/token
  client_id: conformance
  client_secret: ${ONE_RECORD_CLIENT_SECRET}
  scope: ""                         # optional
```

### Receiving notifications

```yaml
receiver:
  listen: 0.0.0.0:8999   # where the suite listens
  outage: 10             # seconds it answers 503 in the retry test
  timeout: 60            # seconds it waits for a notification; raise it for a node whose retries back off longer
other_organization: https://suite.example.com/logistics-objects/partner
```

A node delivers to the subscriber's Organization URI with everything from `/logistics-objects/` replaced by
`/notifications`, so the URI of `other_organization` must lead to `receiver.listen`, directly or through a proxy.
The node also has to be able to authenticate itself there; the receiver accepts any credentials and answers
`POST …/token` with an access token, for a node configured to fetch one.

### Tokens

```yaml
tokens:
  valid: ${TOKEN_VALID}
  expired: ${TOKEN_EXPIRED}
  without_expiry: ${TOKEN_WITHOUT_EXPIRY}
  without_issuer: ${TOKEN_WITHOUT_ISSUER}
  without_agent: ${TOKEN_WITHOUT_AGENT}   # no logistics_agent_uri claim
```

The suite signs nothing: mint them with an issuer the node trusts. `valid` is the control, and each broken one
must differ from it only in what its name says.

### Transport security

With an `https` `base_url` the suite also checks TLS. Behind a reverse proxy this tests the proxy, which is what
a client of the node meets.

The `auth` credentials must be those of the **data holder**, allowed to publish
logistics objects and to decide action requests. The suite needs no data on the
node beforehand: each test publishes what it needs first. Run it against a node or
a tenant meant for testing, since the published objects stay there.

## Running

```sh
one-record-conformance run node.yaml
```

| Option | Effect |
|---|---|
| `--profile core` | only MUST and MUST NOT requirements |
| `--profile recommended` | MUST, MUST NOT, SHOULD and SHOULD NOT |
| `--profile all` | everything, the default |
| `--report-dir DIR` | where the report goes, `report` by default |
| `-k EXPR` | only the tests whose name matches the pytest expression, for example `-k subscription` |
| `-x` | stop at the first failure |
| `-- ARGS` | anything after `--` is passed to pytest, for example `-- -v` or `-- --collect-only -q` |

Data shape tests run in every profile.

| Exit code | Meaning |
|---|---|
| 0 | every test that ran passed (skipped and not tested requirements do not fail a run) |
| 1 | at least one test failed |
| 2 | the node configuration could not be read |
| other | pytest's own exit codes, for example when the run is interrupted |

The run ends with a summary per level in the terminal (passed, failed, skipped,
not tested) and writes the report.

### In CI

The exit code makes the suite a gate. A GitHub Actions job against a node that
the job has already started:

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: pip install git+https://github.com/zabidok/one-record-conformance@v0.3.0
- run: one-record-conformance run node.yaml --profile core
  env:
    ONE_RECORD_TOKEN: ${{ secrets.ONE_RECORD_TOKEN }}
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: conformance-report
    path: report/
```

## Reading the report

`report/report.html` is for people, `report/report.json` is the same data for
tools. Authorization headers and cookies are never written to either.

- **Summary**: per level and per area, how many requirements passed, failed, were
  skipped or are not tested.
- **One entry per testable requirement** of the catalog, grouped by status: its id,
  level, the verbatim quote, a link to the line of the specification, and every
  test that checks it with the HTTP requests and responses it made and, for a
  failure, the message.
- **Data shapes**: each shape with its tests and every SHACL result (severity, focus
  node, path, message).

A requirement's status:

| Status | Meaning |
|---|---|
| passed | every test of the requirement passed |
| failed | at least one of its tests failed: the node does not do what the quote requires |
| skipped | its tests did not run, with the reason, for example: the requirement is `disputed`, cannot be checked from outside, or the configuration lacks what the test needs |
| not tested | the suite has no test for it yet |

A requirement no black-box run can decide (a permission nothing can violate, a status no request can provoke, an
obligation of the other side) is reported as skipped with that reason; the list is
`requirements/2.3.0/_unverifiable.yaml`.

To dispute a failure, start from the quote and the link in the report: if the
specification can be read another way, open an issue here with the requirement
id. A requirement shown to be ambiguous is marked `disputed` and raised with IATA.

## Data shapes

Besides the API requirements, the suite checks that a node keeps a waybill intact.
IATA publishes SHACL shapes for waybills as part of the Data Orchestration work
([shacl-shapes.md](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/Orchestration/shacl-shapes.md)):

| Shape | Validates | Sample published by the suite |
|---|---|---|
| `air-waybill-2026-07` | master and direct air waybills | `sample-waybill-valid.jsonld` from IATA |
| `house-waybill-2026-07` | house waybills and their master | `fixtures/sample-house-waybill.jsonld`, built here (see below) |

Each test publishes its sample on the node, reads every published logistics object
back with `GET`, merges the responses into one graph and validates it with
[pySHACL](https://github.com/RDFLib/pySHACL), without inference, as IATA
prescribes. The samples conform without a single result, so the test expects none
at any severity: any result means the node changed the data, for example lost a
property, changed a datatype or a code-list IRI, or served an embedded object
without an `@id` (the shapes reject blank nodes).
Before validating, the test checks that every published object still has its class
and that the waybills still reach the shape's target nodes (`cargo:MASTER`,
`cargo:HOUSE`, …): the shapes reach a waybill only through them, so a graph that lost
them would conform without being checked.

How a sample is published (`roundtrip.py`): objects whose class inherits from
`cargo:LogisticsObject` are published with `POST /logistics-objects`, dependencies
first; the other objects (`Address`, `Party`, `Value`, …) are embedded in the object
that refers to them, without `@id`, so the node names them. The links that close a
cycle (a waybill and its shipment refer to each other) are added afterwards by a
change request of the holder. A failure of these steps fails the test as "could not
set up", not as a shape result.

These tests carry `@shape('<shape>')` instead of `@requirement`: the shapes are not
part of the API specification. The report lists them in a separate section, *Data
shapes*, with every SHACL result (severity, focus node, path, message); they are
not counted in the requirement coverage, but a failure sets the exit code like any
other test. They run in every `--profile`.

The shapes and the IATA samples are packaged in `shapes/2026-07/`, copied from
`IATA-Cargo/ONE-Record@16def29`: the shapes from
`working_draft/Data-Orchestration/SHACL-Shapes/`, which `shacl-shapes.md` names as
where they are maintained, the samples from
`Documentation_website/docs/Orchestration/assets/shacl/`. The copies of the shapes
on the documentation site differ from the working draft at the same
`dcterms:modified` 2026-11-09: they add `sh:maxCount 1` on `cargo:contactDetails`
and the constraints on `cargo:slac`. Both give the same results on the samples.

The IATA sample carries one value the cargo ontology does not allow:
`cargo:modeQualifier` of the transport movement is the code-list IRI
`code-lists/ModeQualifier#MAIN`, while the property ranges over the
`cargo:ModeQualifier` enumeration (`cargo:MAIN_CARRIAGE`, …). The shapes do not reach
that object, so the sample conforms either way, but a node that validates against the
ontology refuses it. The suite publishes the sample with that value corrected
(`SAMPLE_CORRECTIONS` in `roundtrip.py`); the packaged file stays as IATA published it.

IATA publishes no house waybill sample. The suite's own one keeps the IATA master
waybill whole and adds a house waybill linked to it both ways
(`masterWaybill`, `houseWaybills`) with its own `Shipment`, `Piece` and
`SecurityDeclaration`. It conforms to both shapes without results; a self-test keeps
it so.

## Writing a test

Tests live in `src/onerecord_conformance/suite/`, grouped by topic. Each test
carries the ids of the catalog entries it checks:

```python
import uuid

from onerecord_conformance import requirement
from onerecord_conformance.checks import expect_status


@requirement('LO-HEAD-014')
def test_head_of_an_unknown_logistics_object_is_not_found(node):
    expect_status(node.head(f'/logistics-objects/{uuid.uuid4()}'), 404)
```

The run refuses to start when a test has neither `@requirement` nor `@shape`,
names an id that is not in the catalog, or names a requirement that cannot be
checked against a server. A test of a `disputed` requirement is skipped with the
reason from the catalog.

Fixtures:

| Fixture | What it gives |
|---|---|
| `node` | the HTTP client, authenticated as the data holder |
| `other_node` | the client of the second organization (`other_auth`); the test is skipped without it |
| `requester` | the client a pending change request comes from (needs `other_organization`) |
| `node_config` | the parsed node configuration |
| `server_information` | the response of `GET /` |
| `logistics_object` | the URI of a freshly published `Piece` |

Steps that several tests share, such as requesting and accepting a change, are in
`flows.py`; assertions with readable failure messages are in `checks.py`.

To add a test:

1. Find the requirement in `src/onerecord_conformance/requirements/2.3.0/` (or in
   `report.json` under *not tested*) and note its id.
2. Write the test in the file of its area, publishing whatever it needs through the
   fixtures and flows; never rely on data already on a node.
3. Check it against a real node with `one-record-conformance run node.yaml -k <test name>`.
4. Run the self-tests (below).

## Developing the suite

```sh
git clone https://github.com/zabidok/one-record-conformance
cd one-record-conformance
python3 -m venv .venv && . .venv/bin/activate
pip install -e .
pytest
```

`pytest` in the repository root runs the self-tests in `tests/`: the harness and part of the suite
against a small fake node on a local port, the SHACL layer against the packaged samples,
and the house waybill sample against both shapes.

## Repository layout

```
src/onerecord_conformance/
  requirements/2.3.0/   requirement catalog, one YAML file per specification page
    _dropped.yaml       sentences with RFC 2119 keywords that are not requirements, with the reason
  suite/                the conformance tests
  fixtures/             request bodies the tests publish, the house waybill sample
  shapes/2026-07/       IATA SHACL shapes and waybill samples
  shacl.py, roundtrip.py  SHACL validation; publishing a sample and reading it back
  cli.py, plugin.py     the command and the pytest plugin that ties tests to requirements
  client.py, auth.py    the HTTP client and token handling
  receiver.py           the notification endpoint the suite serves to the node
  report.py             report.html and report.json
examples/               node configuration example
docs/logo.svg           the logo
tests/                  tests of the harness itself, against a fake node
COVERAGE.md             generated coverage report of the existing suites
tools/extract.py        extracts normative sentences and their tables from the specification Markdown
tools/build.py          turns them into the catalog; holds the curated classification and coverage tables
```

## Requirement catalog

Source: [IATA-Cargo/ONE-Record](https://github.com/IATA-Cargo/ONE-Record) at
commit `16def29`, `Documentation_website/docs/API-Security` (ONE Record API 2.3.0,
endorsed by the IATA COTB on 2026-07-25).

Every sentence of the API specification that contains an RFC 2119 keyword
becomes an entry. Tables announced by such a sentence ("the following HTTP
headers MUST be present", "the following status codes MUST be supported") are
split into one entry per row, so that a missing `Last-Modified` header and a
missing `404` are separate requirements.

```yaml
- id: "LO-GET-013"
  level: "MUST"
  actor: "server"
  check: "blackbox"
  source:
    file: "logistics-objects.md"
    line: 200
    section: "Get a Logistics Object > Response"
    url: "https://github.com/IATA-Cargo/ONE-Record/blob/16def29.../logistics-objects.md#L200"
    statement: "logistics-objects:200:1"
  quote: "The following HTTP headers parameters MUST be present in the response:"
  item:
    kind: "resp-header"
    key: "Content-Type"
    text: "The content type that is contained with the HTTP body. | application/ld+json"
    line: 204
  coverage:
    iata: {value: "yes", evidence: "presence only"}
    neone: {value: "contrary", evidence: "exact application/ld+json;charset=UTF-8"}
```

| Field | Values |
|---|---|
| `id` | `<AREA>-<NNN>`; the area is the endpoint or the guideline section (`LO-GET`, `LE-BULK`, `AR-PATCH`, `IG-SER`, `SEC-TLS`, …) |
| `level` | `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY` (RFC 2119 synonyms are folded in) |
| `actor` | who the requirement binds: `server`, `client`, `publisher` (the node sending notifications), `subscriber` |
| `check` | how a black-box suite observes it: `blackbox`; `hook` (needs a data-holder action outside the API); `receiver` (observed at the suite's notification receiver); `tls`; `partial`; `not-provokable` (301, 302, 500); `not-observable`; `client-side`; `out-of-scope` |
| `status` | absent for a normal requirement; `disputed` (with `note`), `duplicate` (with `duplicate_of`), `informative` (normative wording inside a worked example) |
| `coverage` | per existing suite: `yes`, `partial` (part of it, or a stricter variant), `contrary` (checks the opposite of the specification), `no`, with `evidence` pointing into the suite |

The `statement` key (`<page>:<line>:<n>`, the n-th sentence on that line) is
stable for a given specification commit and is what the curated tables in
`tools/build.py` refer to.

## Regenerating the catalog

The catalog and `COVERAGE.md` are generated; edit `tools/build.py`, not the YAML.

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/IATA-Cargo/ONE-Record spec
git -C spec sparse-checkout set Documentation_website/docs/API-Security
python3 tools/extract.py spec/Documentation_website/docs/API-Security > raw.json
python3 tools/build.py raw.json src/onerecord_conformance/requirements/2.3.0 <spec-commit> <iata-collection-commit> <ne-one-commit>
```

Run from the repository root; Python 3, standard library only. On a new specification commit, check the
curated tables in `build.py` against the new extract: their keys carry line
numbers.

## Next in the harness

- SHACL validation of response bodies against the ONE Record ontologies (pyshacl);
- hooks: commands the suite runs for steps the API does not expose, such as the
  data holder accepting an action request in its own backend;
- optional features switched on from the node's `ServerInformation`.

## Attribution

Quotes from the ONE Record specification are © IATA-Cargo, published under the
MIT license, and so are the SHACL shapes and waybill samples in `shapes/`. The NE:ONE suite is referenced by test and class names only; no code
or templates are copied from it.
