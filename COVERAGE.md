# Coverage of ONE Record API 2.3.0 by the existing suites

<!-- GENERATED:BEGIN tools/build.py -->
Spec: IATA-Cargo/ONE-Record@16def29. IATA unit tests: collection at 16def29. NE:ONE Compliance: ne-one@e20aa67.
Coverage was read from the suites' sources (test names, handlers, response templates), not measured by running them.

- Statements with RFC 2119 keywords: 493; not requirements: 22; duplicates and worked examples: 14.
- Requirements: 457, of them disputed: 14.
- Testable from outside against a server (not client-side, not disputed, observable): 365.

Values: yes = the suite has a check aimed at the requirement; partial = checks part of it or a stricter variant; contrary = checks the opposite of the spec; no = no check.

| Area | Testable | IATA yes / partial | NE:ONE yes / partial / contrary | Neither |
|---|---|---|---|---|
| AD | 7 | 3 / 0 | 7 / 0 / 0 | 0 |
| AD-TRUST | 1 | 0 / 0 | 0 / 0 / 0 | 1 |
| AR | 17 | 1 / 1 | 10 / 1 / 0 | 6 |
| AR-GET | 11 | 7 / 0 | 6 / 1 / 1 | 2 |
| AR-PATCH | 10 | 2 / 0 | 5 / 0 / 0 | 5 |
| AR-DELETE | 6 | 2 / 0 | 5 / 0 / 0 | 1 |
| AR-HEAD | 11 | 0 / 0 | 6 / 1 / 0 | 4 |
| FEAT | 1 | 0 / 0 | 0 / 0 / 0 | 1 |
| CON | 8 | 0 / 1 | 0 / 2 / 0 | 6 |
| IG-URI | 4 | 0 / 0 | 0 / 0 / 0 | 4 |
| IG-SER | 28 | 0 / 2 | 2 / 0 / 0 | 26 |
| IG-VER | 3 | 0 / 0 | 0 / 1 / 1 | 1 |
| IG-DM | 8 | 0 / 0 | 1 / 1 / 0 | 6 |
| IG-ERR | 4 | 1 / 0 | 1 / 1 / 0 | 2 |
| IG-I18N | 4 | 1 / 1 | 0 / 3 / 0 | 1 |
| IG-OPS | 1 | 0 / 0 | 0 / 0 / 0 | 1 |
| LE | 6 | 0 / 0 | 1 / 1 / 0 | 4 |
| LE-CREATE | 9 | 5 / 0 | 5 / 1 / 0 | 0 |
| LE-BULK | 20 | 0 / 0 | 17 / 0 / 1 | 2 |
| LE-GET | 10 | 7 / 1 | 5 / 2 / 1 | 1 |
| LE-LIST | 19 | 6 / 0 | 3 / 5 / 1 | 9 |
| LE-HEAD | 17 | 0 / 0 | 4 / 2 / 0 | 11 |
| LO-CREATE | 9 | 3 / 0 | 9 / 0 / 0 | 0 |
| LO-GET | 23 | 11 / 3 | 13 / 4 / 1 | 5 |
| LO-PATCH | 19 | 3 / 2 | 8 / 5 / 1 | 5 |
| LO-AUDIT | 12 | 4 / 1 | 4 / 1 / 1 | 6 |
| LO-HIST | 2 | 2 / 0 | 2 / 0 / 0 | 0 |
| LO-HEAD | 13 | 0 / 0 | 7 / 1 / 0 | 5 |
| NOTIF | 18 | 0 / 0 | 10 / 0 / 0 | 8 |
| SEC-ACL | 7 | 0 / 0 | 4 / 0 / 0 | 3 |
| SEC-AUTH | 3 | 0 / 0 | 0 / 1 / 0 | 2 |
| SEC-TLS | 4 | 0 / 0 | 0 / 0 / 0 | 4 |
| SI | 10 | 5 / 0 | 3 / 1 / 1 | 4 |
| SUB | 4 | 0 / 0 | 0 / 2 / 0 | 2 |
| SUB-GET | 16 | 9 / 0 | 10 / 1 / 1 | 4 |
| SUB-CREATE | 8 | 3 / 0 | 7 / 0 / 0 | 1 |
| VR | 12 | 0 / 0 | 9 / 1 / 1 | 1 |
| **Total** | 365 | 75 / 12 | 164 / 39 / 11 | 144 |

## Checked contrary to the spec

- `AR-GET-003` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `IG-VER-003` (MUST) The ONE Record server MUST inform the ONE Record client about the selected version using the `Content-Type` response header: — neone: demands application/ld+json;charset=UTF-8, rejects ; version=
- `LE-BULK-023` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `LE-GET-005` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `LE-LIST-013` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `LO-GET-013` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `LO-PATCH-017` (MUST) error-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `LO-AUDIT-007` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `SI-011` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `SUB-GET-011` (MUST) resp-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8
- `VR-004` (MUST) error-header `Content-Type` — neone: exact application/ld+json;charset=UTF-8

## Disputed requirements

- `AD-001` [access-delegations:23:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/access-delegations.md#L23): Restriction phrased with MAY ("Only the Holder ... MAY delegate"); read as MUST NOT for anyone else.
- `AD-009` [access-delegations:92:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/access-delegations.md#L92): 403 "Not authorized to submit Delegation Request" conflicts with the Security section of the same endpoint (only authentication is required) and with Example A2, where a party requests access for another party; whether "User of a Logistics Object" means a party with access to it is not defined. Asked in https://github.com/IATA-Cargo/ONE-Record/issues/474.
- `AR-014` [action-requests:44:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/action-requests.md#L44): "MAY be revoked as long as they are in REQUEST_PENDING or REQUEST_ACCEPTED" read together with action-requests:42:1 leaves REQUEST_ACKNOWLEDGED (VerificationRequest) undefined.
- `AR-PATCH-003` [action-requests:396:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/action-requests.md#L396): PATCH /action-requests returns 204 No Content yet requires Location and Type headers in the response; RFC 9110 §10.2.2 defines Location only for 201 and 3xx responses.
- `AR-PATCH-004` [action-requests:396:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/action-requests.md#L396): PATCH /action-requests returns 204 No Content yet requires Location and Type headers in the response; RFC 9110 §10.2.2 defines Location only for 201 and 3xx responses.
- `IG-DM-005` [implementation-guidelines:202:5](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/implementation-guidelines.md#L202): MUST ignore unknown classes/properties "for serialization" conflicts with implementation-guidelines:202:4 (MUST return 400 for data invalid against the ontology) when the unknown IRI arrives in a request body.
- `IG-ERR-004` [implementation-guidelines:291:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/implementation-guidelines.md#L291): hasCode MUST equal the HTTP status code, while the Error table describes hasCode as "a ONE Record application-specific error code". NE:ONE uses reason phrases and sh:Violation IRIs.
- `LE-LIST-001` [logistics-events:475:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-events.md#L475): The request table for GET .../logistics-events requires a Content-Type header on a GET without body.
- `LO-GET-016` [logistics-objects:200:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L200): Revision header is described as "positive" while logistics-objects:376:1 says revision is a non-negative integer and a freshly created LO has revision 1 or 0 depending on reading.
- `LO-PATCH-001` [logistics-objects:360:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L360): Restriction phrased with MAY ("Only the Holder ... MAY make the changes"); read as MUST NOT for anyone else.
- `LO-PATCH-015` [logistics-objects:493:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L493): PATCH /logistics-objects returns "201 Created" with Location of the ChangeRequest; 201 for a request that creates an ActionRequest is consistent with POST endpoints, but the PATCH method itself is not a creation. Keep as written, flag to IATA for confirmation.
- `LO-PATCH-016` [logistics-objects:493:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L493): PATCH /logistics-objects returns "201 Created" with Location of the ChangeRequest; 201 for a request that creates an ActionRequest is consistent with POST endpoints, but the PATCH method itself is not a creation. Keep as written, flag to IATA for confirmation.
- `LO-PATCH-022` [logistics-objects:507:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L507): 403 "Not authorized to update the Logistics Object" conflicts with the Security section of the same endpoint ("a client needs only to be authenticated") and with logistics-objects:361 ("Any authenticated User of a Logistics Object CAN request a Change"); whether "User of a Logistics Object" means a party with access to it is not defined. Asked in https://github.com/IATA-Cargo/ONE-Record/issues/474.
- `LO-HIST-004` [logistics-objects:943:1](https://github.com/IATA-Cargo/ONE-Record/blob/16def29fdcc6f0e4bb9b4480282c4eb15f9252b6/Documentation_website/docs/API-Security/logistics-objects.md#L943): Linked LO URIs in a historical response MUST carry ?at=, but the same URIs are the permanent identifiers of the objects (concepts:102:2); a client comparing @id values breaks.

## Covered by neither suite

### AD-TRUST

- `AD-TRUST-001` (MUST, hook) However, if the holder of the logistics object withdraws access delegation to a second party, it MUST be ensured that the third party's a...

### AR

- `AR-004` (MAY, blackbox) - The `hasRequestStatusHistory` property MAY be used to expose previous request statuses.
- `AR-005` (MUST NOT, blackbox) It MUST NOT contain the current status of the `ActionRequest`.
- `AR-006` (SHOULD, blackbox) - Whenever `hasRequestStatus` changes, the previous value of `hasRequestStatus` and its corresponding `hasRequestStatusSince` value SHOUL...
- `AR-007` (SHOULD, blackbox) - `RequestStatusEntry` records SHOULD be treated as immutable, except for correction of invalid data.
- `AR-023` (MUST, blackbox) When the current status changes, the `hasRequestStatusSince` property MUST be updated to indicate the date and time from which the curren...
- `AR-024` (SHOULD, blackbox) Whenever the status of an ActionRequest changes, the previous value of `hasRequestStatus` and its corresponding `hasRequestStatusSince` S...

### AR-GET

- `AR-GET-012` (MUST, blackbox) status `404`
- `AR-GET-013` (MUST, blackbox) status `415`

### AR-PATCH

- `AR-PATCH-005` (MUST, blackbox) error-header `Content-Type`
- `AR-PATCH-006` (MUST, blackbox) error-header `Content-Language`
- `AR-PATCH-008` (MUST, blackbox) status `400`
- `AR-PATCH-011` (MUST, blackbox) status `404`
- `AR-PATCH-012` (MUST, blackbox) status `415`

### AR-DELETE

- `AR-DELETE-005` (MUST, blackbox) status `404`

### AR-HEAD

- `AR-HEAD-004` (MUST, blackbox) resp-header `Content-Type`
- `AR-HEAD-012` (MUST, blackbox) status `403`
- `AR-HEAD-013` (MUST, blackbox) status `404`
- `AR-HEAD-014` (MUST, blackbox) status `415`

### FEAT

- `FEAT-001` (SHOULD, blackbox) Each version of the logistics object SHOULD be found and retrieved.

### CON

- `CON-003` (MUST, blackbox) A valid Logistics Object URI MUST follow [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986) and MUST look like:
- `CON-004` (MUST, blackbox) This MUST have a URI that points to a data object that inherits from [Organization](https://onerecord.iata.org/ns/cargo#Organization) whi...
- `CON-005` (MUST, blackbox) Therefore, the same URI structure as for Logistics Objects MUST be applied.
- `CON-006` (MUST, blackbox) It MUST uniquely identifies an organization in its data exchanges with other organizations that use ONE Record.
- `CON-007` (MAY, blackbox) As shown below, this Organization URI MAY share the same structure as a Logistics Object URI:
- `CON-008` (MAY, blackbox) Other RDF serializations MAY also be used, because they are interchangeable, e.g.

### IG-URI

- `IG-URI-001` (SHOULD, blackbox) - URIs SHOULD include nouns, not verbs.
- `IG-URI-002` (SHOULD, blackbox) - A Logistics Object URI SHOULD be URL friendly, i.e. avoid unsafe characters that include blank/empty spaces and/or " < > # % { } \| \ ^...
- `IG-URI-003` (SHOULD, blackbox) - It is RECOMMENDED to avoid characters that require URL encoding.
- `IG-URI-004` (SHOULD, blackbox) - For better compatibility, a kebab-case URL naming convention SHOULD be used for the URI components , i.e. only use lower case letters, ...

### IG-SER

- `IG-SER-001` (MUST, blackbox) Every ONE Record server (and every compliant ONE Record client) MUST support at least the expanded document form, the compacted document ...
- `IG-SER-003` (MAY, blackbox) - A JSON-LD document MAY include an `@context` that contains namespaces, vocabularies and more that facilitate the remainder of the data ...
- `IG-SER-005` (MUST, blackbox) - A JSON-LD document MUST include an `@language` property in the `@context` property that specifies the language of the returned data obj...
- `IG-SER-007` (MUST, blackbox) For the purpose of serialization, it MUST be ensured that those embedded objects also have a unique id that can be referenced in other re...
- `IG-SER-008` (SHOULD, blackbox) Nevertheless, it is RECOMMENDED to use the following structure for embedded object ids:
- `IG-SER-010` (MUST, blackbox) Like Logistics Object URIs, embedded object IDs MUST be unique within the domain of the ONE Record server.
- `IG-SER-011` (MUST NOT, blackbox) They MUST NOT change during the lifecycle of the embedded object or its parent object, including when the data is exported as an RDF grap...
- `IG-SER-012` (MUST, blackbox) Nevertheless, in ONE Record each node MUST have a unique `@id` within the document that does not change.
- `IG-SER-014` (MUST, blackbox) Therefore, in ONE Record, a ONE Record server MUST convert bNodes to named resources with proper URIs (i.e. embedded object ids) if those...
- `IG-SER-015` (MUST, blackbox) This is particularly relevant for the [updating of Logistics Objects](logistics-objects.md#update-a-logistics-object) when changes to the...
- `IG-SER-016` (MUST NOT, blackbox) Thus, unlike bNodes in RDF syntaxes,embedded objet ids MUST NOT be recreated each time the document is serialized.
- `IG-SER-017` (MUST, blackbox) For maximum compatibility, every request body that is returned from a ONE Record server as well as the HTTP request and response bodies M...
- `IG-SER-018` (MUST NOT, blackbox) MUST NOT contain non-characters or surrogates.
- `IG-SER-019` (SHOULD, blackbox) It is RECOMMENDED to implement content compression for the ONE Record API, because it improves the data transfer speed and bandwidth util...
- `IG-SER-020` (MUST, blackbox) A list of supported content compressions MUST be provided to ONE Record clients via the [Server Information](server-information.md) endpo...
- `IG-SER-021` (MUST, blackbox) Date and time formats MUST follow [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339#section-5.6).
- `IG-SER-022` (MUST, blackbox) | date     | Dates used in JSON-LD MUST follow YYYY-MM-DD. Dates used in HTTP query parameters MUST follow: YYYYMMDD | 2023-03-01        ...
- `IG-SER-023` (MUST, blackbox) Time durations and intervals MUST be conform to ISO 8601.
- `IG-SER-024` (SHOULD, blackbox) However, whenever possible, explicit expiry dates SHOULD be used in favor of durations and intervals.
- `IG-SER-025` (MUST, blackbox) item `Airline`
- `IG-SER-026` (MUST, blackbox) item `Airport`
- `IG-SER-027` (MUST, blackbox) item `Country`
- `IG-SER-028` (MUST, blackbox) item `Currency`
- `IG-SER-029` (MUST, blackbox) item `Language`
- `IG-SER-030` (MUST, blackbox) Since there MAY be a semantic difference between an empty collection and the absence of a collection property, this difference MUST also ...
- `IG-SER-031` (SHOULD, blackbox) To safe bandwidth, null valued properties SHOULD not be part of the JSON-LD bodies.

### IG-VER

- `IG-VER-004` (SHOULD, blackbox) If no version is specified in the `Accept` request header by the ONE Record client, the ONE Record server SHOULD use the highest supporte...

### IG-DM

- `IG-DM-001` (MUST NOT, blackbox) The ONE Record Server MUST be independent of the version of the data model and MUST NOT require versioning.
- `IG-DM-002` (MUST NOT, blackbox) This means that serialization, e.g. using the JSON-LD format, MUST NOT use versioned IRIs, e.g. https://onerecord.iata.org/ns/cargo#Piece...
- `IG-DM-003` (MUST, partial) The ONE Record Server MUST use the latest cargo Ontology provided by IATA for data validation.
- `IG-DM-007` (MUST, blackbox) This [hasSupportedOntology](https://onerecord.iata.org/ns/api#hasSupportedOntology) property MUST be a list of non-versioned IRIs, e.g. h...
- `IG-DM-008` (MUST, blackbox) Because it might be possible that a ONE Record server caches a copy of the ontologies and is not up-to-date, every ONE Record server MUST...
- `IG-DM-009` (MUST, blackbox) This [hasSupportedOntologyVersion](https://onerecord.iata.org/ns/api#supportedOntologyVersion) property MUST be a list of versioned ontol...

### IG-ERR

- `IG-ERR-002` (SHOULD NOT, blackbox) | **hasTitle**            | a short summary of the problem. A short, human-readable summary of the problem that SHOULD NOT change from oc...
- `IG-ERR-003` (SHOULD, blackbox) [ErrorDetail](https://onerecord.iata.org/ns/api#ErrorDetail) SHOULD contain a human-readable error message that is expected to be read an...

### IG-I18N

- `IG-I18N-001` (SHOULD, blackbox) Therefore, it is necessary to specify the language in which the data will be transmitted and SHOULD be returned.

### IG-OPS

- `IG-OPS-001` (SHOULD, blackbox) It is RECOMMENDED to provide caching information via response HTTP header [Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HT...

### LE

- `LE-001` (MUST NOT, blackbox) They MUST NOT be changed after creation.
- `LE-002` (MUST NOT, blackbox) Events CAN be added by using the HTTP POST method (see [Create a Logistics Event](#create-a-logistics-event)) but MUST NOT be changed or ...
- `LE-003` (MUST, blackbox) - Every Logistics Events MUST an URI, that follows the following structure:
- `LE-006` (MUST, blackbox) Each Logistics Event MUST have globally unique IRI and MUST have a unique identifier in the context of its parent Logistics Object.

### LE-BULK

- `LE-BULK-001` (MAY, blackbox) To reduce the number of HTTP calls required and improve efficiency, a ONE Record server MAY support the creation of a single Logistics Ev...
- `LE-BULK-005` (MAY, blackbox) Support for this endpoint is OPTIONAL.

### LE-GET

- `LE-GET-012` (MUST, blackbox) status `403`

### LE-LIST

- `LE-LIST-003` (MUST, blackbox) query `created-after`
- `LE-LIST-004` (MUST, blackbox) query `created-before`
- `LE-LIST-005` (MUST, blackbox) query `occurred-after`
- `LE-LIST-006` (MUST, blackbox) query `occurred-before`
- `LE-LIST-007` (MUST, blackbox) query `sort`
- `LE-LIST-008` (MUST, blackbox) query `limit`
- `LE-LIST-009` (MUST, blackbox) query `skip`
- `LE-LIST-021` (MUST, blackbox) status `403`
- `LE-LIST-022` (MUST, blackbox) status `404`

### LE-HEAD

- `LE-HEAD-002` (MUST, blackbox) query `event-code`
- `LE-HEAD-003` (MUST, blackbox) query `created-after`
- `LE-HEAD-004` (MUST, blackbox) query `created-before`
- `LE-HEAD-005` (MUST, blackbox) query `occurred-after`
- `LE-HEAD-006` (MUST, blackbox) query `occurred-before`
- `LE-HEAD-007` (MUST, blackbox) query `sort`
- `LE-HEAD-008` (MUST, blackbox) query `limit`
- `LE-HEAD-009` (MUST, blackbox) query `skip`
- `LE-HEAD-011` (MUST, blackbox) resp-header `Content-Type`
- `LE-HEAD-020` (MUST, blackbox) status `403`
- `LE-HEAD-021` (MUST, blackbox) status `404`

### LO-GET

- `LO-GET-004` (SHOULD, blackbox) Although linking logistics objects instead of embedding logistics objects is the preferred and RECOMMENDED approach, to reduce the number...
- `LO-GET-006` (MUST, blackbox) The ONE Record server MUST only resolve and replace linked Logistics Objects that are published on the same ONE Record server.
- `LO-GET-007` (MAY, blackbox) Furthermore, there ONE Record server MAY not resolve and replace linked Logistics Events.
- `LO-GET-008` (MUST, blackbox) Logistics Events MUST be accessed using the `/logistics-events` endpoint.
- `LO-GET-027` (MUST, blackbox) status `415`

### LO-PATCH

- `LO-PATCH-007` (MUST, hook) - After a [ChangeRequest](https://onerecord.iata.org/ns/api#ChangeRequest) is accepted, other pending ChangeRequests that affect the same...
- `LO-PATCH-008` (MUST NOT, blackbox) - The PATCH operation MUST NOT be used to create logistics objects; only linking to an existing object is allowed in a [ChangeRequest](ht...
- `LO-PATCH-009` (MUST NOT, blackbox) - The PATCH operation MUST NOT be used to link a [LogisticsEvent](https://onerecord.iata.org/ns/cargo#LogisticsEvent) to a Logistics Object.
- `LO-PATCH-010` (MUST, blackbox) The ONE Record server MUST reject requested changes that contain operations to the [events](https://onerecord.iata.org/ns/cargo#events) p...
- `LO-PATCH-023` (MUST, blackbox) status `404`

### LO-AUDIT

- `LO-AUDIT-002` (MUST, blackbox) query `updated-from`
- `LO-AUDIT-003` (MUST, blackbox) query `updated-to`
- `LO-AUDIT-004` (MUST, blackbox) query `status`
- `LO-AUDIT-013` (MUST, blackbox) status `403`
- `LO-AUDIT-014` (MUST, blackbox) status `404`
- `LO-AUDIT-015` (MUST, blackbox) status `415`

### LO-HEAD

- `LO-HEAD-003` (MUST, blackbox) resp-header `Content-Type`
- `LO-HEAD-013` (MUST, blackbox) status `403`
- `LO-HEAD-014` (MUST, blackbox) status `404`
- `LO-HEAD-015` (MUST, blackbox) status `415`
- `LO-HEAD-017` (MUST NOT, blackbox) The `HEAD` method is identical to the `GET` but the server MUST NOT return a message/body in the response.

### NOTIF

- `NOTIF-006` (MUST, blackbox) - The ONE Record Notificatons MUST support HTTP 1.1
- `NOTIF-007` (MUST, tls) - The ONE Record Notificatons MUST support TLS 1.2
- `NOTIF-009` (MUST NOT, receiver) If the subscriber is not authorized, the logistics object body MUST NOT be included in the notification.
- `NOTIF-011` (MUST, blackbox) status `400`
- `NOTIF-013` (MUST, blackbox) status `403`
- `NOTIF-014` (MUST, blackbox) status `404`
- `NOTIF-015` (MUST, blackbox) status `405`
- `NOTIF-019` (SHOULD, receiver) The notification will include a link to the Logistics Event via the defined [hasEventType](https://onerecord.iata.org/ns/api#hasEventType...

### SEC-ACL

- `SEC-ACL-002` (MUST, blackbox) - Every ONE Record server MUST support at least the following permissions: [GET_LOGISTICS_OBJECT](https://onerecord.iata.org/ns/api#GET_L...
- `SEC-ACL-006` (MAY, blackbox) In ONE Record, access to resources MAY be handled by using Access Control Lists (ACLs) stored in the backend systems of the ONE Record Se...
- `SEC-ACL-007` (MUST, blackbox) The implementor of ONE Record server MUST implement **Single Authorization** and **Public Authorization** while **Group Authorization** i...

### SEC-AUTH

- `SEC-AUTH-001` (MUST, blackbox) However, the JSON Web Token MUST follow the specifications defined in the [JWT section](#json-web-token).
- `SEC-AUTH-002` (MUST NOT, blackbox) - "exp" (Expiration Time) Claim : The "exp" (expiration time) claim identifies the expiration time on or after which the JWT MUST NOT be ...

### SEC-TLS

- `SEC-TLS-001` (MUST, tls) - Every ONE Record server MUST force the use of TLS for every ONE Record endpoint.
- `SEC-TLS-002` (MUST, tls) - Eery ONE Record MUST support TLS 1.2 or newer.
- `SEC-TLS-003` (MUST, tls) Furthermore, every ONE Record MUST set the minium TLS version to 1.2.
- `SEC-TLS-004` (SHOULD, tls) - mTLS is RECOMMENDED for highly sensitive data exchange using ONE Record

### SI

- `SI-006` (MUST, blackbox) status `403`
- `SI-007` (MUST, blackbox) status `404`
- `SI-008` (MUST, blackbox) status `405`
- `SI-009` (MUST, blackbox) status `415`

### SUB

- `SUB-001` (MUST, blackbox) - A [Subscription](https://onerecord.iata.org/ns/api#Subscription) MUST be immutable (unchangeable object), i.e. a [Subscription](https:/...
- `SUB-002` (MUST, blackbox) - Updating a [Subscription](https://onerecord.iata.org/ns/api#Subscription) requires to delete/revoke the active [Subscription](https://o...

### SUB-GET

- `SUB-GET-005` (MUST, receiver) If a subscriber was not available at the time, then the publisher MUST need to queue and retry to notify the Subscriber.
- `SUB-GET-010` (MAY, blackbox) This list of subscriptions MAY also be empty.
- `SUB-GET-016` (MUST, blackbox) status `403`
- `SUB-GET-017` (MUST, blackbox) status `422`

### SUB-CREATE

- `SUB-CREATE-009` (MUST, blackbox) status `422`

### VR

- `VR-010` (MUST, blackbox) status `404`

<!-- GENERATED:END tools/build.py -->
