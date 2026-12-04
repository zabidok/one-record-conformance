import json
import re
import sys
from collections import Counter, defaultdict

RAW, OUT_DIR, SPEC_SHA, IATA_REF, NEONE_REF = sys.argv[1:6]

ENDPOINTS = [
    ('logistics-objects.md', 'Create a Logistics Object', 'LO-CREATE'),
    ('logistics-objects.md', 'Get a Logistics Object', 'LO-GET'),
    ('logistics-objects.md', 'Update a Logistics Object', 'LO-PATCH'),
    ('logistics-objects.md', 'Get Audit Trail of a Logistics Object', 'LO-AUDIT'),
    ('logistics-objects.md', 'Retrieve a historical Logistics Object', 'LO-HIST'),
    ('logistics-objects.md', 'Retrieve Logistics Object metadata', 'LO-HEAD'),
    ('logistics-events.md', 'Logistics Events URI', 'LE'),
    ('logistics-events.md', 'Create a Logistics Event', 'LE-CREATE'),
    ('logistics-events.md', 'Create multiple Logistics Events', 'LE-BULK'),
    ('logistics-events.md', 'Get a Logistics Event', 'LE-GET'),
    ('logistics-events.md', 'Get Logistic Events of a Logistics Object', 'LE-LIST'),
    ('logistics-events.md', 'Get Logistics Events metadata', 'LE-HEAD'),
    ('logistics-events.md', '', 'LE'),
    ('action-requests.md', 'Get Action Request Details', 'AR-GET'),
    ('action-requests.md', 'Update an Action Request', 'AR-PATCH'),
    ('action-requests.md', 'Revoke Action Request', 'AR-DELETE'),
    ('action-requests.md', 'Get Action Request Metadata', 'AR-HEAD'),
    ('action-requests.md', '', 'AR'),
    ('subscriptions.md', 'Get Subscription information as Publisher', 'SUB-GET'),
    ('subscriptions.md', 'Subscribe to Logistics Objects', 'SUB-CREATE'),
    ('subscriptions.md', 'Unsubscribe', 'SUB-UNSUB'),
    ('subscriptions.md', '', 'SUB'),
    ('notifications.md', '', 'NOTIF'),
    ('access-delegations.md', 'Trust Chains', 'AD-TRUST'),
    ('access-delegations.md', '', 'AD'),
    ('verifications.md', '', 'VR'),
    ('server-information.md', '', 'SI'),
    ('concepts.md', '', 'CON'),
    ('api-features.md', '', 'FEAT'),
    ('implementation-guidelines.md', 'URI Structure', 'IG-URI'),
    ('implementation-guidelines.md', 'Serialization and Data Formats', 'IG-SER'),
    ('implementation-guidelines.md', 'Versioning > API Versioning', 'IG-VER'),
    ('implementation-guidelines.md', 'Versioning > Data Model Versioning', 'IG-DM'),
    ('implementation-guidelines.md', 'Error Handling', 'IG-ERR'),
    ('implementation-guidelines.md', 'Internationalization (i18n)', 'IG-I18N'),
    ('implementation-guidelines.md', '', 'IG-OPS'),
    ('security/access-control.md', '', 'SEC-ACL'),
    ('security/authn-application-layer.md', '', 'SEC-AUTH'),
    ('security/authn-transport-layer.md', '', 'SEC-TLS'),
]

DROP = {
    'index:39:1': 'RFC 2119 conventions sentence',
    'glossary:11:1': 'definition of JWKS (identity provider, not the ONE Record server)',
    'concepts:42:1': 'negated statement, no requirement',
    'concepts:92:1': 'descriptive',
    'implementation-guidelines:5:1': 'preamble',
    'implementation-guidelines:5:2': 'preamble',
    'implementation-guidelines:8:1': 'preamble',
    'implementation-guidelines:14:1': 'preamble of the list that follows',
    'implementation-guidelines:34:1': 'preamble of the list that follows',
    'implementation-guidelines:169:1': 'restates concepts:102:2',
    'implementation-guidelines:443:1': 'descriptive',
    'implementation-guidelines:452:1': 'descriptive',
    'access-delegations:9:1': 'describes an example',
    'access-delegations:13:1': 'describes an example',
    'access-delegations:165:1': 'descriptive',
    'logistics-objects:16:1': 'rationale',
    'logistics-objects:336:1': 'descriptive',
    'action-requests:366:1': 'rationale',
    'subscriptions:7:1': 'preamble',
    'notifications:6:1': 'preamble, restates notifications:3:1',
    'logistics-events:116:1': 'preamble; the headers it announces are in logistics-events:118:1',
    'logistics-events:230:2': 'preamble; the entries it announces are in logistics-events:230:1',
}

DUPLICATE = {
    'action-requests:46:1': 'action-requests:23:1',
    'action-requests:48:1': 'action-requests:24:1',
    'action-requests:50:1': 'action-requests:25:1',
    'action-requests:52:1': 'action-requests:26:1',
    'action-requests:52:2': 'action-requests:26:2',
    'action-requests:54:1': 'action-requests:27:1',
    'action-requests:58:1': 'action-requests:29:1',
    'action-requests:60:1': 'action-requests:30:1',
    'implementation-guidelines:54:1': 'implementation-guidelines:32:1',
    'logistics-events:695:1': 'logistics-events:552:1',
}

INFORMATIVE_EXAMPLE = {'logistics-objects:527:1', 'logistics-objects:558:1', 'logistics-objects:587:1', 'logistics-objects:620:1'}

ACTOR = {
    'logistics-objects:367:1': 'client',
    'logistics-objects:939:1': 'client',
    'implementation-guidelines:79:1': 'client',
    'implementation-guidelines:173:1': 'client',
    'implementation-guidelines:173:2': 'client',
    'implementation-guidelines:402:2': 'client',
    'implementation-guidelines:405:1': 'client',
    'logistics-events:189:1': 'client',
    'logistics-events:195:2': 'client',
    'logistics-events:212:2': 'client',
    'logistics-events:212:3': 'client',
    'action-requests:258:1': 'client',
    'subscriptions:426:1': 'client',
    'subscriptions:421:1': 'subscriber',
    'subscriptions:111:2': 'subscriber',
    'subscriptions:17:1': 'publisher',
    'subscriptions:18:1': 'publisher',
    'subscriptions:19:1': 'publisher',
    'subscriptions:152:1': 'publisher',
    'notifications:143:1': 'publisher',
    'implementation-guidelines:467:1': 'server',
}

# check: how a black-box suite can observe the requirement
CHECK = {
    'logistics-objects:364:1': 'partial',
    'implementation-guidelines:72:1': 'blackbox',
    'implementation-guidelines:82:2': 'not-observable',
    'implementation-guidelines:459:1': 'not-observable',
    'implementation-guidelines:471:1': 'not-observable',
    'implementation-guidelines:467:1': 'not-observable',
    'implementation-guidelines:202:3': 'partial',
    'implementation-guidelines:235:1': 'blackbox',
    'subscriptions:18:1': 'not-observable',
    'subscriptions:17:1': 'receiver',
    'subscriptions:19:1': 'receiver',
    'subscriptions:152:1': 'receiver',
    'subscriptions:421:1': 'not-observable',
    'subscriptions:421:1': 'not-observable',
    'notifications:143:1': 'receiver',
    'notifications:233:1': 'receiver',
    'authn-transport-layer:34:1': 'tls',
    'authn-transport-layer:35:1': 'tls',
    'authn-transport-layer:35:2': 'tls',
    'authn-transport-layer:89:1': 'tls',
    'notifications:17:1': 'blackbox',
    'notifications:18:1': 'tls',
    'authn-application-layer:193:1': 'out-of-scope',
    'authn-application-layer:189:1': 'out-of-scope',
    'authn-application-layer:28:1': 'blackbox',
    'access-delegations:172:1': 'hook',
    'action-requests:36:1': 'hook',
    'action-requests:30:1': 'hook',
    'action-requests:256:2': 'hook',
    'logistics-objects:369:1': 'hook',
    'logistics-objects:781:1': 'hook',
    'api-features:24:1': 'blackbox',
}

DISPUTED = {
    'logistics-objects:493:1': 'PATCH /logistics-objects returns "201 Created" with Location of the ChangeRequest; 201 for a request that creates an ActionRequest is consistent with POST endpoints, but the PATCH method itself is not a creation. Keep as written, flag to IATA for confirmation.',
    'action-requests:396:1': 'PATCH /action-requests returns 204 No Content yet requires Location and Type headers in the response; RFC 9110 §10.2.2 defines Location only for 201 and 3xx responses.',
    'logistics-objects:943:1': 'Linked LO URIs in a historical response MUST carry ?at=, but the same URIs are the permanent identifiers of the objects (concepts:102:2); a client comparing @id values breaks.',
    'implementation-guidelines:291:1': 'hasCode MUST equal the HTTP status code, while the Error table describes hasCode as "a ONE Record application-specific error code". NE:ONE uses reason phrases and sh:Violation IRIs.',
    'implementation-guidelines:202:5': 'MUST ignore unknown classes/properties "for serialization" conflicts with implementation-guidelines:202:4 (MUST return 400 for data invalid against the ontology) when the unknown IRI arrives in a request body.',
    'action-requests:44:1': '"MAY be revoked as long as they are in REQUEST_PENDING or REQUEST_ACCEPTED" read together with action-requests:42:1 leaves REQUEST_ACKNOWLEDGED (VerificationRequest) undefined.',
    'logistics-objects:200:1': 'Revision header is described as "positive" while logistics-objects:376:1 says revision is a non-negative integer and a freshly created LO has revision 1 or 0 depending on reading.',
    'logistics-events:475:1': 'The request table for GET .../logistics-events requires a Content-Type header on a GET without body.',
    'access-delegations:23:1': 'Restriction phrased with MAY ("Only the Holder ... MAY delegate"); read as MUST NOT for anyone else.',
    'logistics-objects:360:1': 'Restriction phrased with MAY ("Only the Holder ... MAY make the changes"); read as MUST NOT for anyone else.',
    'logistics-objects:507:1': '403 "Not authorized to update the Logistics Object" conflicts with the Security section of the same endpoint ("a client needs only to be authenticated") and with logistics-objects:361 ("Any authenticated User of a Logistics Object CAN request a Change"); whether "User of a Logistics Object" means a party with access to it is not defined. Asked in https://github.com/IATA-Cargo/ONE-Record/issues/474.',
    'access-delegations:92:1': '403 "Not authorized to submit Delegation Request" conflicts with the Security section of the same endpoint (only authentication is required) and with Example A2, where a party requests access for another party; whether "User of a Logistics Object" means a party with access to it is not defined. Asked in https://github.com/IATA-Cargo/ONE-Record/issues/474.',
}

DISPUTED_ITEM = {'logistics-objects:200:1': 'Revision', 'logistics-objects:507:1': '403', 'access-delegations:92:1': '403'}

NOT_PROVOKABLE = {'301', '302', '500'}

# Coverage of the two existing suites, by endpoint and item kind.
# Values: yes, partial, contrary, no. Evidence is a short pointer into the suite.
I, N = 'iata', 'neone'
COV_ITEMS = {
    # (endpoint, kind, key): {suite: (value, evidence)}
    ('LO-CREATE', 'resp-header', 'Location'): {I: ('yes', 'Logistics Objects/Create/*'), N: ('yes', 'PostLogisticsObjectHandler')},
    ('LO-CREATE', 'resp-header', 'Type'): {I: ('yes', 'Logistics Objects/Create/*'), N: ('yes', 'PostLogisticsObjectHandler')},
    ('LO-CREATE', 'status', '201'): {I: ('yes', 'Logistics Objects/Create/*'), N: ('yes', 'PostLogisticsObject*')},
    ('LO-CREATE', 'status', '400'): {N: ('yes', 'PostLogisticsObject#givenAccessToken_whenUndefinedObjectIsPosted_*')},
    ('LO-CREATE', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LO-CREATE', 'status', '403'): {N: ('yes', 'PostLogisticsObject#givenNonDataHolderAccessToken_*')},
    ('LO-CREATE', 'status', '409'): {N: ('yes', 'PostLogisticsObject#givenPieceWithPredefinedIriExists_*')},
    ('LO-CREATE', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('LO-GET', 'query', 'embedded'): {I: ('partial', 'Logistics Objects/Get/Get created Shipment with Piece embedded (status and headers only)'), N: ('yes', 'GetLogisticsObject#givenShipmentWithPiece_whenGetParams_*')},
    ('LO-GET', 'query', 'at'): {I: ('yes', 'Logistics Objects/Get/Get Historical Logistics Object 200|404'), N: ('yes', 'GetLogisticsObject#givenPieceCreated_andIsUpdated_*')},
    ('LO-GET', 'resp-header', 'Content-Type'): {I: ('yes', 'presence only'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LO-GET', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('LO-GET', 'resp-header', 'Type'): {I: ('yes', 'Check type header'), N: ('yes', 'GetLogisticsObjectHandler')},
    ('LO-GET', 'resp-header', 'Revision'): {I: ('yes', 'presence'), N: ('yes', 'value checked')},
    ('LO-GET', 'resp-header', 'Latest-Revision'): {I: ('yes', 'presence'), N: ('yes', 'value checked')},
    ('LO-GET', 'resp-header', 'Last-Modified'): {I: ('yes', 'presence'), N: ('partial', 'captured, compared with HEAD')},
    ('LO-GET', 'status', '200'): {I: ('yes', 'Logistics Objects/Get/*'), N: ('yes', 'GetLogisticsObjectHandler')},
    ('LO-GET', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LO-GET', 'status', '403'): {N: ('yes', 'AccessDelegationRequest#*')},
    ('LO-GET', 'status', '404'): {I: ('yes', 'Get a not Existing Logistics Object'), N: ('yes', 'GetLogisticsObject (at before creation)')},
    ('LO-GET', 'status', '415'): {},
    ('LO-PATCH', 'resp-header', 'Location'): {I: ('yes', 'Logistics Objects/Patch/*'), N: ('yes', 'ActionRequestCreationHandler')},
    ('LO-PATCH', 'resp-header', 'Type'): {I: ('yes', 'Logistics Objects/Patch/*'), N: ('yes', 'ActionRequestCreationHandler')},
    ('LO-PATCH', 'error-header', 'Content-Type'): {I: ('yes', 'Wrong Patch Operation, presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LO-PATCH', 'error-header', 'Content-Language'): {N: ('partial', 'exact en-US')},
    ('LO-PATCH', 'status', '201'): {I: ('yes', 'Logistics Objects/Patch/*'), N: ('yes', 'UpdateLogisticsObject#*')},
    ('LO-PATCH', 'status', '400'): {I: ('yes', 'Wrong Patch Operation'), N: ('yes', 'UpdateLogisticsObject#*ViolatingTheShapesConstraints*')},
    ('LO-PATCH', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LO-PATCH', 'status', '403'): {N: ('yes', 'UpdateLogisticsObject#givenNonDataHolderAccessToken_*')},
    ('LO-PATCH', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('LO-PATCH', 'status', '422'): {N: ('yes', 'UpdateLogisticsObject#*Revoked*')},
    ('LO-AUDIT', 'resp-header', 'Content-Type'): {I: ('yes', 'Get Piece Audit Trail, presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LO-AUDIT', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('LO-AUDIT', 'status', '200'): {I: ('yes', 'Get Piece Audit Trail'), N: ('yes', 'AuditTrail#*')},
    ('LO-AUDIT', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LO-HEAD', 'resp-header', 'Content-Language'): {N: ('partial', 'exact en-US')},
    ('LO-HEAD', 'resp-header', 'Type'): {N: ('yes', 'HeadLogisticsObjectHandler')},
    ('LO-HEAD', 'resp-header', 'Revision'): {N: ('yes', 'HeadLogisticsObjectHandler')},
    ('LO-HEAD', 'resp-header', 'Latest-Revision'): {N: ('yes', 'HeadLogisticsObjectHandler')},
    ('LO-HEAD', 'resp-header', 'Last-Modified'): {N: ('yes', 'HeadLogisticsObjectHandler')},
    ('LO-HEAD', 'status', '200'): {N: ('yes', 'LogisticsObjectMetadata#*')},
    ('LE-CREATE', 'resp-header', 'Location'): {I: ('yes', 'Logistics Events/Create/*'), N: ('yes', 'PostLogisticsEventHandler')},
    ('LE-CREATE', 'resp-header', 'Type'): {I: ('yes', 'Logistics Events/Create/*')},
    ('LE-CREATE', 'status', '201'): {I: ('yes', 'Logistics Events/Create/*'), N: ('yes', 'LogisticsEvent#*')},
    ('LE-CREATE', 'status', '400'): {N: ('yes', 'LogisticsEvent#*BadRequest*')},
    ('LE-CREATE', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LE-CREATE', 'status', '403'): {N: ('partial', 'PostLogisticsEventsBulk (per target only)')},
    ('LE-CREATE', 'status', '404'): {I: ('yes', 'Add event on a not existing Logistics Object')},
    ('LE-CREATE', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('LE-BULK', 'status', '207'): {N: ('yes', 'PostLogisticsEventsBulk#*')},
    ('LE-BULK', 'status', '400'): {N: ('yes', 'PostLogisticsEventsBulk#*BadRequest*')},
    ('LE-BULK', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LE-BULK', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('LE-BULK', 'resp-header', 'Content-Type'): {N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LE-BULK', 'entry', 'api:hasHTTPStatus'): {N: ('yes', 'PostLogisticsEventsBulk templates')},
    ('LE-BULK', 'entry', 'api:hasLogisticsObject'): {N: ('yes', 'PostLogisticsEventsBulk templates')},
    ('LE-BULK', 'entry', 'api:hasLogisticsEvent'): {N: ('yes', 'PostLogisticsEventsBulk templates')},
    ('LE-BULK', 'entry', 'api:hasError'): {N: ('yes', 'givenShipmentWithAccess_andPieceWithout_*')},
    ('LE-GET', 'resp-header', 'Content-Type'): {I: ('yes', 'presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LE-GET', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('LE-GET', 'resp-header', 'Last-Modified'): {I: ('yes', 'presence'), N: ('partial', 'captured')},
    ('LE-GET', 'status', '200'): {I: ('yes', 'Get a Logistics Event'), N: ('yes', 'LogisticsEvent#*')},
    ('LE-GET', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LE-GET', 'status', '404'): {I: ('yes', 'Get a not existing Logistics Event')},
    ('LE-LIST', 'query', 'event-code'): {I: ('yes', 'Get all Logistics Events DEP'), N: ('partial', 'invalid codes -> 400 only')},
    ('LE-LIST', 'resp-header', 'Content-Type'): {I: ('yes', 'presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('LE-LIST', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('LE-LIST', 'resp-header', 'Last-Modified'): {N: ('partial', 'captured, compared with HEAD')},
    ('LE-LIST', 'status', '200'): {I: ('yes', 'Get all Logistics Events*'), N: ('yes', 'LogisticsEvent#*')},
    ('LE-LIST', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('LE-HEAD', 'resp-header', 'Content-Language'): {N: ('partial', 'exact en-US')},
    ('LE-HEAD', 'resp-header', 'Last-Modified'): {N: ('yes', 'HeadLogisticsEventsHandler')},
    ('LE-HEAD', 'status', '200'): {N: ('yes', 'HeadLogisticsEventsHandler')},
    ('AR-GET', 'resp-header', 'Content-Type'): {I: ('yes', 'presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('AR-GET', 'resp-header', 'Content-Language'): {I: ('yes', 'presence')},
    ('AR-GET', 'resp-header', 'Type'): {I: ('yes', 'Check type header'), N: ('yes', 'GetActionRequestHandler')},
    ('AR-GET', 'resp-header', 'Last-Modified'): {I: ('yes', 'presence'), N: ('partial', 'captured')},
    ('AR-GET', 'status', '200'): {I: ('yes', 'Action Requests/Get/*'), N: ('yes', 'GetActionRequestHandler')},
    ('AR-GET', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('AR-GET', 'status', '403'): {N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    ('AR-PATCH', 'query', 'status'): {I: ('yes', 'Validate Change Request'), N: ('yes', 'PatchActionRequestHandler')},
    ('AR-PATCH', 'resp-header', 'Location'): {I: ('yes', 'Approve Action Request'), N: ('yes', 'PatchActionRequestHandler')},
    ('AR-PATCH', 'resp-header', 'Type'): {I: ('yes', 'Approve Action Request'), N: ('yes', 'PatchActionRequestHandler')},
    ('AR-PATCH', 'status', '204'): {I: ('yes', 'Validate Change Request'), N: ('yes', 'PatchActionRequestHandler')},
    ('AR-PATCH', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('AR-PATCH', 'status', '403'): {N: ('yes', '*#givenNonDataHolderAccessToken_whenPatch*')},
    ('AR-PATCH', 'status', '422'): {N: ('yes', 'VerificationRequest#*UpdatedToRequestAcceptedByDataHolder_thenFails')},
    ('AR-DELETE', 'status', '204'): {I: ('yes', 'Delete Action Request'), N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    ('AR-DELETE', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('AR-DELETE', 'status', '403'): {N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    ('AR-DELETE', 'status', '422'): {N: ('yes', 'UpdateLogisticsObject#givenPieceCreated_andChangeRequested_andAccepted_whenChangeRequestIsRevoked_thenError')},
    ('AR-HEAD', 'resp-header', 'Content-Language'): {N: ('partial', 'exact en-US')},
    ('AR-HEAD', 'resp-header', 'Type'): {N: ('yes', 'HeadActionRequestHandler')},
    ('AR-HEAD', 'resp-header', 'Last-Modified'): {N: ('yes', 'HeadActionRequestHandler')},
    ('AR-HEAD', 'status', '200'): {N: ('yes', 'ActionRequestMetadata#*')},
    ('SUB-GET', 'query', 'topicType'): {I: ('yes', 'Subscriptions/Get/*'), N: ('yes', 'SubscriptionProposal#*')},
    ('SUB-GET', 'query', 'topic'): {I: ('yes', 'Subscriptions/Get/*'), N: ('yes', 'SubscriptionProposal#*')},
    ('SUB-GET', 'resp-header', 'Content-Type'): {I: ('yes', 'presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('SUB-GET', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('SUB-GET', 'status', '200'): {I: ('yes', 'Subscriptions/Get/*'), N: ('yes', 'SubscriptionProposal#*')},
    ('SUB-GET', 'status', '400'): {I: ('yes', 'Get Subscription for a non Logistics Object'), N: ('yes', 'SubscriptionProposal#*')},
    ('SUB-CREATE', 'resp-header', 'Location'): {I: ('yes', 'Subscriptions/Create/*'), N: ('yes', 'ActionRequestCreationHandler')},
    ('SUB-CREATE', 'resp-header', 'Type'): {I: ('yes', 'Subscriptions/Create/*'), N: ('yes', 'ActionRequestCreationHandler')},
    ('SUB-CREATE', 'status', '201'): {I: ('yes', 'Subscriptions/Create/*'), N: ('yes', 'SubscriptionRequest#*')},
    ('SUB-CREATE', 'status', '400'): {N: ('yes', 'SubscriptionRequest#*BadRequest*')},
    ('SUB-CREATE', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('SUB-CREATE', 'status', '403'): {N: ('yes', 'SubscriptionRequest#givenNonDataHolderAccessToken_*')},
    ('SUB-CREATE', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('AD', 'resp-header', 'Location'): {I: ('yes', 'Check Location contains action-requests'), N: ('yes', 'ActionRequestCreationHandler')},
    ('AD', 'resp-header', 'Type'): {I: ('yes', 'Access Delegations/Post/*'), N: ('yes', 'ActionRequestCreationHandler')},
    ('AD', 'status', '201'): {I: ('yes', 'Access Delegations/Post/*'), N: ('yes', 'AccessDelegationRequest#*')},
    ('AD', 'status', '400'): {N: ('yes', 'AccessDelegationRequest#*BadRequest*')},
    ('AD', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('AD', 'status', '403'): {N: ('yes', 'AccessDelegationRequest#givenNonDataHolderAccessToken_*')},
    ('AD', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('VR', 'resp-header', 'Location'): {N: ('yes', 'ActionRequestCreationHandler')},
    ('VR', 'resp-header', 'Type'): {N: ('yes', 'ActionRequestCreationHandler')},
    ('VR', 'error-header', 'Content-Type'): {N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('VR', 'error-header', 'Content-Language'): {N: ('partial', 'exact en-US')},
    ('VR', 'status', '201'): {N: ('yes', 'VerificationRequest#*')},
    ('VR', 'status', '400'): {N: ('yes', 'VerificationRequest#*BadRequest*')},
    ('VR', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('VR', 'status', '403'): {N: ('yes', 'VerificationRequest#givenNonDataHolderAccessToken_*')},
    ('VR', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('VR', 'status', '422'): {N: ('yes', 'VerificationRequest#*')},
    ('SI', 'resp-header', 'Content-Type'): {I: ('yes', 'presence'), N: ('contrary', 'exact application/ld+json;charset=UTF-8')},
    ('SI', 'resp-header', 'Content-Language'): {I: ('yes', 'presence'), N: ('partial', 'exact en-US')},
    ('SI', 'resp-header', 'Last-Modified'): {I: ('yes', 'presence')},
    ('SI', 'status', '200'): {I: ('yes', 'Server Information'), N: ('yes', 'ServerInformation#*')},
    ('SI', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('SI', 'status', '415'): {},
    ('NOTIF', 'status', '204'): {N: ('yes', 'Notification#givenAccessToken_whenNotificationIsSent_thenNoError')},
    ('NOTIF', 'status', '401'): {N: ('yes', 'Unauthorized#*')},
    ('NOTIF', 'status', '415'): {N: ('yes', 'UnsupportedMediaTypeJson#*')},
    ('IG-I18N', 'resp-header', 'Content-Language'): {I: ('partial', 'presence on most GETs'), N: ('partial', 'exact en-US')},
    ('LO-HEAD', 'status', '401'): {N: ('yes', 'Unauthorized#* (every DefaultCallDefinitions endpoint)')},
    ('LE-HEAD', 'status', '401'): {N: ('yes', 'Unauthorized#* (every DefaultCallDefinitions endpoint)')},
    ('AR-HEAD', 'status', '401'): {N: ('yes', 'Unauthorized#* (every DefaultCallDefinitions endpoint)')},
    ('SUB-GET', 'status', '401'): {N: ('yes', 'Unauthorized#* (every DefaultCallDefinitions endpoint)')},
    ('NOTIF', 'req-header', 'Accept'): {N: ('yes', 'DeferredNotifications: Accept advertises application/ld+json')},
}

COV_STATEMENTS = {
    'concepts:102:1': {I: ('partial', '@id under baseUrl'), N: ('partial', 'SHACL + templates')},
    'concepts:102:2': {N: ('partial', 'PostLogisticsObject#*PredefinedIri*')},
    'logistics-objects:3:1': {N: ('yes', 'PostLogisticsObject#*UndefinedObject*, *PieceIsPostedAsLogisticsEvent*')},
    'logistics-objects:155:1': {I: ('yes', 'Logistics Objects/Get/*'), N: ('yes', 'GetLogisticsObject#*')},
    'logistics-objects:155:2': {I: ('partial', 'field presence'), N: ('yes', 'templates')},
    'logistics-objects:159:1': {I: ('yes', 'Get modified Piece'), N: ('yes', 'UpdateLogisticsObject#*')},
    'logistics-objects:165:2': {I: ('partial', 'status only'), N: ('yes', 'GetLogisticsObject#givenShipmentWithPiece_whenGetParams_*')},
    'logistics-objects:197:1': {I: ('yes', 'Logistics Objects/Get/*'), N: ('yes', 'GetLogisticsObjectHandler')},
    'logistics-objects:211:1': {N: ('partial', 'templates')},
    'logistics-objects:211:2': {N: ('partial', 'templates, embedded=true')},
    'logistics-objects:362:1': {I: ('partial', 'Get Patch Action Request'), N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    'logistics-objects:360:1': {N: ('yes', 'UpdateLogisticsObject#givenNonDataHolderAccessToken_*')},
    'logistics-objects:364:1': {N: ('partial', 'UpdateLogisticsObject#givenTwoPieces_*')},
    'logistics-objects:365:1': {N: ('partial', 'UpdateLogisticsObject#givenTwoPieces_*')},
    'logistics-objects:365:2': {N: ('partial', 'UpdateLogisticsObject#givenTwoPieces_*')},
    'logistics-objects:372:1': {N: ('partial', 'UpdateLogisticsObject#givenTwoPieces_*')},
    'logistics-objects:373:1': {N: ('yes', 'UpdateLogisticsObject#givenPieceCreated_whenEmptyEmbeddedObjectIsAdded_*')},
    'logistics-objects:376:1': {I: ('partial', 'Revision different from Latest revisions'), N: ('yes', 'Latest-Revision values')},
    'logistics-objects:781:1': {I: ('partial', 'Validate Change Request'), N: ('yes', 'UpdateLogisticsObject#*')},
    'logistics-objects:838:1': {I: ('yes', 'Get Piece Audit Trail'), N: ('yes', 'AuditTrail#*')},
    'logistics-objects:934:1': {I: ('yes', 'Get Historical Logistics Object 200'), N: ('yes', 'GetLogisticsObject#givenPieceCreated_andIsUpdated_*')},
    'logistics-objects:934:2': {I: ('yes', 'at=20190926T075830Z'), N: ('yes', 'DATE_TIME_QUERY_PARAM_FORMATTER')},
    'logistics-objects:996:1': {N: ('yes', 'LogisticsObjectMetadata#*')},
    'logistics-events:5:1': {},
    'logistics-events:10:1': {N: ('partial', 'PostLogisticsEventsBulk (eventFor)')},
    'logistics-events:11:1': {N: ('yes', 'LogisticsEvent#givenLogisticsEventWithoutEventDate_*')},
    'logistics-events:25:1': {I: ('yes', 'Add event on a not existing Logistics Object')},
    'logistics-events:189:2': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:189:2': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:191:1': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:212:1': {N: ('yes', 'PostLogisticsEventsBulk#*BadRequest*')},
    'logistics-events:214:1': {N: ('yes', 'PostLogisticsEventsBulk#*BadRequest*')},
    'logistics-events:228:1': {N: ('yes', 'PostLogisticsEventsBulk#*')},
    'logistics-events:228:2': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:230:1': {N: ('yes', 'PostLogisticsEventsBulk templates')},
    'logistics-events:267:1': {N: ('yes', 'Unauthorized#*')},
    'logistics-events:269:1': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:269:2': {N: ('yes', 'PostLogisticsEventsBulk#givenShipmentWithAccess_andPieceWithout_*')},
    'logistics-events:363:1': {I: ('yes', 'Get a Logistics Event'), N: ('yes', 'LogisticsEvent#*')},
    'logistics-events:363:2': {I: ('partial', 'field presence'), N: ('yes', 'templates')},
    'logistics-events:383:1': {I: ('yes', 'Get a Logistics Event'), N: ('yes', 'LogisticsEvent#*')},
    'logistics-events:501:1': {I: ('yes', 'Get all Logistics Events*'), N: ('yes', 'LogisticsEvent#*')},
    'logistics-events:497:1': {I: ('yes', 'event-code=DEP')},
    'logistics-events:527:1': {N: ('partial', 'templates')},
    'logistics-events:552:1': {N: ('partial', 'HEAD vs GET Last-Modified')},
    'logistics-events:682:1': {N: ('yes', 'HeadLogisticsEventsHandler')},
    'action-requests:23:1': {N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    'action-requests:24:1': {I: ('partial', 'hasRequestStatus presence'), N: ('yes', 'GetActionRequestHandler')},
    'action-requests:25:1': {N: ('partial', 'templates')},
    'action-requests:34:1': {I: ('yes', 'Get Action Request'), N: ('yes', 'GetActionRequestHandler')},
    'action-requests:36:1': {N: ('yes', '*#givenNonDataHolderAccessToken_whenPatch*')},
    'action-requests:38:1': {N: ('yes', 'VerificationRequest#givenNonDataHolderAccessToken_*')},
    'action-requests:40:1': {N: ('yes', 'UpdateLogisticsObject#givenChangeRequestByDataHolder_whenIsAutoAccepted_*, VerificationRequest#*AutoAcknowledged*')},
    'action-requests:42:1': {N: ('yes', 'UpdateLogisticsObject#givenPieceCreated_andChangeRequested_andAccepted_whenChangeRequestIsRevoked_thenError')},
    'action-requests:23:1': {N: ('yes', 'UpdateLogisticsObject#givenChangeRequest_whenGet_andRevokeActionRequest_*')},
    'action-requests:24:1': {I: ('partial', 'hasRequestStatus presence'), N: ('yes', 'GetActionRequestHandler')},
    'action-requests:30:1': {N: ('yes', 'UpdateLogisticsObject#givenTwoPieces_*_thenAssumesFailedStatus')},
    'action-requests:256:1': {N: ('yes', 'VerificationRequest#*REQUEST_REVOKED*')},
    'action-requests:256:2': {N: ('yes', 'UpdateLogisticsObject#givenTwoPieces_*_thenAssumesFailedStatus')},
    'action-requests:278:1': {I: ('yes', 'Get Action Request'), N: ('yes', 'GetActionRequestHandler')},
    'action-requests:310:1': {I: ('yes', 'Action Requests/Get/*'), N: ('yes', 'SubscriptionRequest#*_thenCanBeRetrieved')},
    'action-requests:467:1': {I: ('yes', 'Delete Action Request'), N: ('yes', 'UpdateLogisticsObject#*Revoke*')},
    'action-requests:512:1': {N: ('yes', 'ActionRequestMetadata#*')},
    'action-requests:531:1': {N: ('yes', 'ActionRequestMetadata#*')},
    'access-delegations:25:1': {N: ('yes', 'AccessDelegationRequest#*_thenCanBeRetrieved')},
    'access-delegations:23:1': {N: ('yes', 'AccessDelegationRequest#givenNonDataHolderAccessToken_*')},
    'verifications:164:1': {N: ('yes', 'AuditTrail#*VerificationRequest*')},
    'subscriptions:15:1': {},
    'subscriptions:17:1': {N: ('partial', 'SubscriptionRequest#*_thenNotificationsAreReceived (delivery, no retry)')},
    'subscriptions:19:1': {N: ('partial', 'SubscriptionRequest#*_thenNotificationsAreReceived (delivery, no retry)')},
    'subscriptions:107:1': {I: ('yes', 'Subscribe to a Logistics Object'), N: ('yes', 'SubscriptionRequest#*')},
    'subscriptions:111:1': {N: ('yes', 'SubscriptionProposal#*')},
    'subscriptions:111:2': {N: ('yes', 'SubscriptionProposal#*LOGISTICS_OBJECT_IDENTIFIER')},
    'subscriptions:137:1': {I: ('yes', 'Subscribe to a Logistics Object'), N: ('yes', 'SubscriptionRequest#*_thenCanBeRetrieved')},
    'subscriptions:193:1': {I: ('yes', 'Subscriptions/Get/*'), N: ('yes', 'SubscriptionProposal#*')},
    'notifications:3:1': {N: ('yes', 'Notification#*')},
    'notifications:13:1': {N: ('yes', 'Notification#*')},
    'notifications:14:1': {N: ('yes', 'Notification#*')},
    'notifications:15:1': {N: ('yes', 'Notification#*')},
    'notifications:16:1': {N: ('yes', 'Notification#*')},
    'notifications:164:1': {N: ('yes', 'Notification#*')},
    'server-information:3:1': {I: ('yes', 'Server Information'), N: ('yes', 'ServerInformation#*')},
    'implementation-guidelines:36:1': {I: ('partial', 'Response contains @id'), N: ('yes', 'SHACL on every response')},
    'implementation-guidelines:38:1': {I: ('partial', 'Response contains @type'), N: ('yes', 'SHACL on every response')},
    'implementation-guidelines:181:1': {N: ('contrary', 'demands application/ld+json;charset=UTF-8, rejects ; version=')},
    'implementation-guidelines:188:1': {N: ('partial', 'ServerInformation SHACL')},
    'implementation-guidelines:202:4': {N: ('yes', '*ViolatingTheShapesConstraints*')},
    'implementation-guidelines:209:1': {N: ('partial', 'ServerInformation SHACL')},
    'implementation-guidelines:235:1': {I: ('yes', 'status codes'), N: ('yes', 'status codes')},
    'implementation-guidelines:291:1': {I: ('partial', 'hasCode presence'), N: ('contrary', 'templates expect reason phrases ("Conflict") and sh:Violation IRIs')},
    'implementation-guidelines:327:1': {N: ('partial', '*WithDetails*')},
    'implementation-guidelines:400:1': {I: ('yes', 'hasSupportedLanguage'), N: ('partial', 'ServerInformation SHACL')},
    'implementation-guidelines:402:1': {N: ('partial', 'expects Content-Language en-US everywhere')},
    'implementation-guidelines:411:1': {I: ('partial', 'presence on most GETs'), N: ('partial', 'exact en-US')},
    'access-control:23:1': {N: ('yes', 'AccessDelegationRequest#*')},
    'access-control:25:1': {N: ('yes', 'AccessDelegationRequest#* (403 before delegation)')},
    'access-control:25:2': {N: ('yes', 'AccessDelegationRequest#* (403 before delegation)')},
    'access-control:25:3': {N: ('yes', 'AccessDelegationRequest#* (403 before delegation)')},
    'authn-application-layer:358:1': {N: ('partial', 'Unauthorized#givenATokenSignedByARandomKey_* (invalid only, not expired)')},
    'authn-application-layer:98:1': {},
}


def endpoint(x):
    for f, h, code in ENDPOINTS:
        if x['file'] != f:
            continue
        if h == '' or x['section'] == h or x['section'].startswith(h + ' >'):
            return code
    raise SystemExit('no endpoint for ' + x['key'] + ' ' + x['section'])


def item_kind(quote):
    q = quote.lower()
    if 'query parameters' in q:
        return 'query'
    if 'otherwise, an `error`' in q:
        return 'error-header'
    if 'in the request' in q or 'in the post request' in q or 'in the patch request' in q:
        return 'req-header'
    if 'header' in q and 'response' in q:
        return 'resp-header'
    if 'status code' in q or 'response codes' in q:
        return 'status'
    if 'each entry' in q or 'multistatusresponse' in q:
        return 'entry'
    if 'response' in q:
        return 'resp-header'
    return 'item'


def anchor_url(x):
    path = x['file'][:-3]
    return f'https://github.com/IATA-Cargo/ONE-Record/blob/{SPEC_SHA}/Documentation_website/docs/API-Security/{x["file"]}#L{x["line"]}'


def coverage(cov):
    out = {}
    for suite in (I, N):
        v = cov.get(suite)
        out[suite] = {'value': v[0], 'evidence': v[1]} if v else {'value': 'no'}
    return out


raw = json.load(open(RAW))
by_key = {x['key']: x for x in raw}

bulk = by_key['logistics-events:230:1']
bulk['items'] = [
    {'key': 'api:hasHTTPStatus', 'text': 'the HTTP status code for that individual target (201, 403, or 404)', 'line': 232},
    {'key': 'api:hasLogisticsObject', 'text': 'the URI of the target Logistics Object', 'line': 233},
    {'key': 'api:hasLogisticsEvent', 'text': 'the URI of the newly created Logistics Event (only present when api:hasHTTPStatus is 201)', 'line': 234},
    {'key': 'api:hasError', 'text': 'an api:Error object (only present when api:hasHTTPStatus is 403 or 404)', 'line': 235},
]
by_key['logistics-events:118:1']['quote'] = by_key['logistics-events:116:1']['quote'] + ' ' + by_key['logistics-events:118:1']['quote']

seq = Counter()
reqs = []
dropped = []
for x in raw:
    key = x['key']
    if key in DROP:
        dropped.append({'source': key, 'reason': DROP[key], 'quote': x['quote']})
        continue
    ep = endpoint(x)
    base = {
        'level': x['level'],
        'actor': ACTOR.get(key, 'client' if item_kind(x['quote']) == 'req-header' else 'server'),
        'check': CHECK.get(key, 'blackbox'),
        'source': {'file': x['file'], 'line': x['line'], 'section': x['section'], 'url': anchor_url(x), 'statement': key},
        'quote': x['quote'],
    }
    if base['actor'] == 'client' and key not in CHECK:
        base['check'] = 'client-side'
    if key in INFORMATIVE_EXAMPLE:
        base['status'] = 'informative'
        base['note'] = 'Normative wording inside a worked example; covered by the PATCH requirements it illustrates.'
        base['check'] = 'n/a'
    if key in DUPLICATE:
        base['status'] = 'duplicate'
        base['duplicate_of'] = DUPLICATE[key]
    if key in DISPUTED and key not in DISPUTED_ITEM:
        base['status'] = 'disputed'
        base['note'] = DISPUTED[key]
    items = x.get('items') or []
    kind = item_kind(x['quote'])
    if items and kind != 'req-header':
        for it in items:
            seq[ep] += 1
            r = dict(base)
            r['id'] = f'{ep}-{seq[ep]:03d}'
            r['item'] = {'kind': kind, 'key': it['key'], 'text': it['text'], 'line': it['line']}
            if kind == 'status' and it['key'] in NOT_PROVOKABLE:
                r['check'] = 'not-provokable'
            if kind == 'status' and it['key'] == '405':
                r['check'] = 'blackbox'
            if r['check'] == 'blackbox' and base['actor'] == 'server' and ep in ('LO-PATCH', 'AR-PATCH', 'VR') and kind == 'status' and it['key'] == '422':
                r['check'] = 'hook'
            if DISPUTED_ITEM.get(key) == it['key']:
                r['status'] = 'disputed'
                r['note'] = DISPUTED[key]
            r['coverage'] = coverage(COV_ITEMS.get((ep, kind, it['key']), {}))
            reqs.append(r)
    else:
        seq[ep] += 1
        r = dict(base)
        r['id'] = f'{ep}-{seq[ep]:03d}'
        if items:
            r['items'] = [it['key'] for it in items]
        if kind == 'req-header' and ep == 'NOTIF':
            r['actor'] = 'publisher'
            r['check'] = 'receiver'
            r['coverage'] = coverage(COV_ITEMS.get(('NOTIF', 'req-header', 'Accept'), {}))
        else:
            r['coverage'] = coverage(COV_STATEMENTS.get(key, {}))
        reqs.append(r)

id_of = {}
for r in reqs:
    id_of.setdefault(r['source']['statement'], r['id'])
for r in reqs:
    if r.get('duplicate_of'):
        r['duplicate_of'] = id_of[r['duplicate_of']]

ORDER = ['id', 'level', 'actor', 'check', 'status', 'duplicate_of', 'source', 'quote', 'item', 'items', 'note', 'coverage']


def yq(s):
    return json.dumps(s, ensure_ascii=False)


def dump(r, ind=''):
    lines = []
    first = True
    for k in ORDER:
        if k not in r:
            continue
        v = r[k]
        p = (ind + '- ') if first else (ind + '  ')
        first = False
        if isinstance(v, dict):
            lines.append(f'{p}{k}:')
            for kk, vv in v.items():
                if isinstance(vv, dict):
                    lines.append(f'{ind}    {kk}: {{' + ', '.join(f'{a}: {yq(b)}' for a, b in vv.items()) + '}')
                else:
                    lines.append(f'{ind}    {kk}: {yq(vv)}')
        elif isinstance(v, list):
            lines.append(f'{p}{k}: [' + ', '.join(yq(a) for a in v) + ']')
        else:
            lines.append(f'{p}{k}: {yq(v)}')
    return '\n'.join(lines)


files = defaultdict(list)
for r in reqs:
    files[r['source']['file'].replace('security/', 'security-').replace('.md', '')].append(r)

header = (
    '# ONE Record API 2.3.0 requirement catalog (draft)\n'
    f'# Spec: IATA-Cargo/ONE-Record@{SPEC_SHA}, Documentation_website/docs/API-Security (MIT, (c) IATA-Cargo)\n'
    f'# Coverage of IATA unit tests: collection "ONE Record API Unit Tests 2025-07" @ {IATA_REF}\n'
    f'# Coverage of NE:ONE Compliance: ne-one@{NEONE_REF}, test/one-record-compliance-it\n'
    '# Coverage was read from the suites\' sources (test names, handlers, templates), not measured by a run.\n'
    '# Generated by tools/build.py from tools/extract.py output; edit the tables in build.py, not this file.\n'
)
import os
os.makedirs(OUT_DIR, exist_ok=True)
for name, rs in files.items():
    with open(os.path.join(OUT_DIR, name + '.yaml'), 'w') as f:
        f.write(header + '\n' + '\n\n'.join(dump(r) for r in rs) + '\n')
with open(os.path.join(OUT_DIR, '_dropped.yaml'), 'w') as f:
    f.write(header + '# Sentences with RFC 2119 keywords that are not requirements.\n\n' + '\n\n'.join(dump(d) for d in dropped) + '\n')
json.dump(reqs, open(os.path.join(OUT_DIR, '..', 'catalog.json'), 'w'), indent=1, ensure_ascii=False)
print(len(reqs), 'requirements,', len(dropped), 'dropped')


def testable(r):
    return (r.get('status') not in ('duplicate', 'informative', 'disputed')
            and r['actor'] != 'client'
            and r['check'] in ('blackbox', 'hook', 'receiver', 'tls', 'partial'))


def label(r):
    it = r.get('item')
    if it:
        return f"{it['kind']} `{it['key']}`"
    q = r['quote']
    return q if len(q) <= 140 else q[:137] + '...'


area_order = []
for r in reqs:
    a = r['id'].rsplit('-', 1)[0]
    if a not in area_order:
        area_order.append(a)
real = [r for r in reqs if r.get('status') not in ('duplicate', 'informative')]
T = [r for r in reqs if testable(r)]
md = []
md.append('# Coverage of ONE Record API 2.3.0 by the existing suites')
md.append('')
md.append('<!-- GENERATED:BEGIN tools/build.py -->')
md.append(f'Spec: IATA-Cargo/ONE-Record@{SPEC_SHA[:7]}. IATA unit tests: collection at {IATA_REF[:7]}. NE:ONE Compliance: ne-one@{NEONE_REF[:7]}.')
md.append('Coverage was read from the suites\' sources (test names, handlers, response templates), not measured by running them.')
md.append('')
md.append(f'- Statements with RFC 2119 keywords: {len(reqs) + len(dropped)}; not requirements: {len(dropped)}; duplicates and worked examples: {len(reqs) - len(real)}.')
md.append(f'- Requirements: {len(real)}, of them disputed: {sum(r.get("status") == "disputed" for r in real)}.')
md.append(f'- Testable from outside against a server (not client-side, not disputed, observable): {len(T)}.')
md.append('')
md.append('Values: yes = the suite has a check aimed at the requirement; partial = checks part of it or a stricter variant; contrary = checks the opposite of the spec; no = no check.')
md.append('')
md.append('| Area | Testable | IATA yes / partial | NE:ONE yes / partial / contrary | Neither |')
md.append('|---|---|---|---|---|')
tot = Counter()
for a in area_order:
    rs = [r for r in T if r['id'].rsplit('-', 1)[0] == a]
    if not rs:
        continue
    ci = Counter(r['coverage']['iata']['value'] for r in rs)
    cn = Counter(r['coverage']['neone']['value'] for r in rs)
    nn = sum(r['coverage']['iata']['value'] == 'no' and r['coverage']['neone']['value'] == 'no' for r in rs)
    md.append(f"| {a} | {len(rs)} | {ci['yes']} / {ci['partial']} | {cn['yes']} / {cn['partial']} / {cn['contrary']} | {nn} |")
    tot.update({'t': len(rs), 'iy': ci['yes'], 'ip': ci['partial'], 'ny': cn['yes'], 'np': cn['partial'], 'nc': cn['contrary'], 'nn': nn})
md.append(f"| **Total** | {tot['t']} | {tot['iy']} / {tot['ip']} | {tot['ny']} / {tot['np']} / {tot['nc']} | {tot['nn']} |")
md.append('')
md.append('## Checked contrary to the spec')
md.append('')
for r in T:
    for s in (I, N):
        c = r['coverage'][s]
        if c['value'] == 'contrary':
            md.append(f"- `{r['id']}` ({r['level']}) {label(r)} — {s}: {c.get('evidence', '')}")
md.append('')
md.append('## Disputed requirements')
md.append('')
for r in real:
    if r.get('status') == 'disputed':
        md.append(f"- `{r['id']}` [{r['source']['statement']}]({r['source']['url']}): {r['note']}")
md.append('')
md.append('## Covered by neither suite')
md.append('')
for a in area_order:
    rs = [r for r in T if r['id'].rsplit('-', 1)[0] == a and r['coverage']['iata']['value'] == 'no' and r['coverage']['neone']['value'] == 'no']
    if not rs:
        continue
    md.append(f'### {a}')
    md.append('')
    for r in rs:
        md.append(f"- `{r['id']}` ({r['level']}, {r['check']}) {label(r)}")
    md.append('')
md.append('<!-- GENERATED:END tools/build.py -->')
with open('COVERAGE.md', 'w') as f:
    f.write('\n'.join(md) + '\n')
