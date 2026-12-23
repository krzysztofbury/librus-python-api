# Modern messaging: explicit backend and 0.5.0 qualification

The modern composer at `https://wiadomosci.librus.pl/nowy/` is a separate
messaging backend from the legacy Synergia HTML routes implemented in 0.4.6.
Successful modern recipient discovery does not qualify legacy lookup or sending.
0.4.7 implements an explicit, offline-qualified modern backend. No automatic
fallback, account-setting mutation or cross-backend ID reuse is implemented.
0.5.0 qualification observed one separately approved sole-recipient send and its
created/sent acknowledgement, independently confirmed by the owner in the official
sent UI. This is not universal receipt/layout qualification or recipient reading.

## 0.4.11 offline session recovery

A launch redirect to an exact native login route reports SESSION_EXPIRED, not
ACCESS_DENIED, without following it. Since 1.11.4 so does a launch answered 200
with Synergia's logged-out page (`is_logged_out_page`), which a session gets
after a request such as `/eusprawiedliwienia` ended it (librus-mcp#136; any
other 200 is still UNSUPPORTED_CAPABILITY). That page proves nothing was
applied and the operation's own request has not been sent, so a read signs in
again once and repeats; a session just signed in that gets it fails as PARSE.
A send never signs in again by itself: it fails as SESSION_EXPIRED,
NOT_DISPATCHED, as for the native login redirect. Foreign origins, mismatched login/token/target
and unsupported handoff shapes remain denied. At the 0.4.11 checkpoint this
classification did not establish a replacement live handoff layout; the subsequent
0.5 qualification is recorded below.

Every modern send freshly verifies the existing side-effect-free modern identity
GET before dispatch. Cold binding already includes this GET; a warm binding adds
one GET to the caller's shared budget. Failure leaves NOT_DISPATCHED. Modern
401/403 and transport/validation errors clear modern binding/cookies/cache without
discarding a valid legacy session. Since 1.8.2 a cancelled mailbox read or a
reached limit keeps them, as native reads do, unless the limit was the cookie
count, which empties the jar; a body that does not parse still clears them, since
a session the upstream no longer knows may be answered with one. Recipient reads
and the attachment resolver follow the same rule. Identity binding and sends keep
the stricter rule. A proven native launch expiry still expires
native state. Existing retry-safe flags are unchanged: a later explicit call may
rebind modern state, but this slice never automatically retries a modern read or
write. Revalidation cannot prevent expiry between GET and POST; potential dispatch
still means UNKNOWN until a definitive acknowledgement and is never replayed.

## Independently observed read-only discovery

The separately approved 0.5 launch-only diagnostic independently established an
additional exact namespace, `pobierz12`, with the same login/target/source field
facts. An initial exact-number candidate preserved `pobierz28`, but the next
installed verification returned `pobierz31` and safely stopped before handoff.
The owner then approved a bounded server-selected namespace family: `pobierz`
followed by 1-3 ASCII digits. This bound is library compatibility policy, not
evidence that every number exists or proof of the numbering algorithm. The
candidate follows only the validated URL actually returned, never constructs
alternative namespaces, retries a handoff or falls back. Origin, exact login,
token limits, fixed target/source and terminal route checks remain unchanged.
See [modern-launch-diagnostics.md](modern-launch-diagnostics.md) for scope closure,
policy decision, original regressions and installed live qualification status.
The fourth approved installed scope successfully followed one validated numbered
handoff, then stopped at modern identity parsing. No identity/recipient acceptance
or send was established by that scope. All scopes are closed; the next identity
diagnostic used a fresh approval.
The fifth shape-only scope established that modern `accountId` is a JSON integer;
its decimal value, names, string role and origin matched the verified native
owner. No identity was accepted by that diagnostic. The candidate now normalizes
only bounded non-negative identity integers to decimal strings before the existing
owner/name comparison. Recipient identifiers remain unchanged; bool, float,
negative and oversized identity values remain parse errors. This diagnostic alone
did not qualify installed identity and council verification.
That verification passed in the sixth freshly approved installed scope: native
and modern sender matched, and the exact saved class-qualified council leaf
matched uniquely. Fourteen requests, one credential submission, no send, scope
closed. This qualifies one explicit account/council context, not arbitrary roles
or directories. The seventh scope then executed its separately approved sole send;
its exact receipt and unchanged UNKNOWN history are recorded in
[modern-launch-diagnostics.md](modern-launch-diagnostics.md).

One separately approved account context used the qualified installed 0.4.6 wheel
for initial authentication and identity, followed by a private investigation
adapter for staged GET requests. The adapter reused the same account session,
native scheduler and one shared 32-request/byte/deadline budget. Requests did not
follow redirects or execute app scripts automatically. Exact handoffs and
subsequent routes were reviewed before each dispatch. One credential submission
and 19 HTTP requests were used. No sending, mailbox content, settings changes,
downloads, deletes or read-once requests occurred.

Observed flow and boundaries:

- The authenticated legacy composer links `/wiadomosci3` as the new-system entry.
  That route redirects to a modern MultiDomainLogon token handoff, then `/nowy`.
  Token URLs and cookies are credentials: private, used once and never retained
  in public evidence. Public HTML/assets alone do not prove authentication.
- The captured modern HTML references app bundles; those reference
  `/nowy/config.json`. Its observed API base is `/api` on the modern origin.
- `GET /api/me` identifies the modern account. Its account ID matched the
  independently verified native owner ID; the account role and origin system
  also matched the selected context. This is identity verification, not license
  to merge account sessions or caches.
- `GET /api/receivers/types?includeClass=true` supplies directory type metadata.
  The observed council type is `parentsCouncil`. The shipped app maps that type
  to the students-and-attendants group route, not the class-parents route.
  A type the library has no route for is listed with `lookup_supported=False`;
  its id may hold letters, digits and underscores (`specialistRegister_1`,
  observed from 2026-12-19, #257). Any other id fails the read.
- On 2026-10-06 a parent login was not offered `classParents`, and a direct read
  of `/api/receivers/groups/class-parents` returned 403. The library requests a
  directory only for a type reference the account advertised, so parents never
  reach that route.
- Expanding that branch performs
  `GET /api/receivers/groups/students-and-attendants?receiverType=parentsCouncil`.
  The observed response contains `classes`, each with a class `label` and a
  nested `receivers` array. Leaf entries contain `accountId`, `userId` and `name`.
  The one privately intended class-qualified recipient resolved uniquely.

This establishes one populated council layout on one account only. It does not
establish universal type/class layouts, absent/disabled recipients, virtual
classes, pagination or send compatibility. Scope ended after discovery; unused
requests authorize no rerun, additional council or live send.

## Independent offline browser check

Chromium rendered the captured app bundles against the exact captured composer,
config, account identity, type metadata and council response bytes. All browser
network requests were intercepted in an offline, service-worker-disabled context.
The receiver dialog and council/class branch were expanded without selecting a
recipient, saving a draft or sending. The unique intended leaf rendered under
the intended class, and its DOM leaf key matched the JSON recipient account ID.

Ancillary subject captions, crossed-out-student metadata and signatures used
explicit invented empty stubs; CSS was stubbed. Unread-count, external fonts and
any other non-allowlisted traffic were blocked, including telemetry in earlier
offline attempts. This verifies the directory's account-ID mapping and tree
semantics, not styling, unrelated account data or whole-app live compatibility.
The inspected app code is an external behavior reference only. No bundles,
implementation excerpts, private captures or derived personal fixtures were
incorporated in the repository. The implementation uses independently authored
synthetic fixtures, not sanitized copies of private response data.

## Implemented scope and remaining live gates

Prioritize explicit modern-backend support over guessing legacy class selectors.
No retirement date or universal migration policy for legacy messaging has been
established. Account settings must not be silently toggled to select a backend.

The approved 0.4.7 scope implements the following boundaries:

1. Preserve existing 0.4.6
   single-use attempts, cancellation/uncertainty semantics and shared budgets.
2. Modern origin, authentication handoff and all enabled routes are centralized
   in `config.py`, with matching OpenAPI operations and original offline wire
   proofs. The investigation adapter is not a shipped library interface.
3. Separate `ModernRecipientTypeReference` and `ModernRecipientReference` bind
   the independent account alias and modern backend. Modern
   recipient `accountId`, modern `userId` and legacy recipient IDs must not be
   conflated or accepted across backends without separately established proof.
4. `prepare_modern_send` validates locally without I/O; its attempt uses the same
   single-use and potential-dispatch semantics as legacy sending. The JSON contract
   is source-informed by three separately approved unauthenticated public-asset
   GETs, with zero credentials, account data, script execution or sends. Topic is
   UTF-8 Base64; body is HTML-escaped plain text encoded as UTF-8 Base64 because
   the modern reader interprets decoded content as HTML and converts newlines to
   breaks. Recipient payload contains `accountId`, never `userId`. Fixed fields
   are `storageId=null` and `category="normal"`; CC/BCC, groups, OSIN accounts,
   uploads, replies, forwards, signatures and drafts are excluded.
    A successful HTTP response alone remains UNKNOWN. The 0.5 candidate accepts
    only HTTP 201/application-json with exact `data` containing positive bounded
    integer `messageId` and `status="sent"`. This observed envelope establishes
    upstream acceptance, not recipient reading. Explicit allowlisted source-informed
    denial codes on HTTP 400/422 can establish REJECTED; rejection envelopes remain
    unqualified live.
5. Qualification covers source and installed wheel/sdist under representative
    offline load, including one-dispatch fault proofs and account/backend isolation.
    The 0.5 sole-recipient manual test had separate exact-payload and live-budget
    approval. Its scope is closed; discovery approval is not send approval.

`modern_identity`, `modern_recipient_types` and `modern_recipients` are ordinary
bounded reads with explicit max-age caching. The original slice supported only
`parentsCouncil`; the same-PR communication continuation adds allowlisted school
employee and class/student/parent branches, explicit virtual query selection,
modern mailbox lists and consent-gated content/attachment metadata. See
[modern-communication.md](modern-communication.md) for precise live/offline gates.
Unsupported type metadata is returned with `lookup_supported=False`.
Directory parsing accepts only the established one-nested-array class shape,
preserving class labels and unique account IDs; unsupported or ambiguous shapes
raise errors rather than returning partial results. Empty classes are synthetic
offline cases, not claims about observed live empty-directory semantics.

Authentication manually inspects one native launch redirect and one modern
handoff redirect. Both are non-retryable and budgeted; the token, encoded login,
target, source and destination are allowlisted before dispatch. No composer or
JavaScript fetch is needed at runtime. Modern identity must match the native
owner ID and available names. Modern cookies are never copied into the legacy
jar, and legacy cookies are never copied into the modern jar. Invalidation and
shutdown clear/close both account-owned contexts. Limits and token syntax are
conservative library policy, not universal upstream guarantees.

Optional API persistence supplies durable confirmation binding, atomic claims
and conservative crash recovery for modern attempts too. Human approval and
manual reconciliation remain application-owned. Consumer migration, merge and publication
remain separate gates. See [sending.md](sending.md) and [../VERIFICATION.md](../VERIFICATION.md).

## Archive mailbox and unread counters (1.1.0)

Observed on 2026-10-06 on one parent login in the owner's browser session, list
views only; no message was opened. The web app lists the archive with
`GET /api/archive/inbox/messages` and `GET /api/archive/outbox/messages`, using
the same `page`/`limit` query as the current mailbox. Their items had the
ordinary inbox and outbox shapes; the envelope adds a boolean
`archivingInProgress`. The 1.1.0 notes recorded it as false, but only its type
had been read. The 1.2.1 live release check found it `true` on every archive
page of all four configured logins, including the one whose archive the web app
listed normally, so it is a status flag, not a blocker. The same app requests `GET /api/inbox/unreadMessagesCount` on every
view. Its `data` object held fourteen integers: `inbox`, `notes`, `alerts`,
`substitutions`, `absences`, `justifications` and `trash`, plus
`archive`-prefixed counterparts. All were zero.

Not enabled, pending populated evidence: the notes folder (the inbox filtered by
`category=1,6`, empty on this login), trash (`/api/trash-bin/messages`, empty),
archived trash (its items mix sender and receiver fields), drafts (`/api/drafts`,
a different item shape) and any archived content route. Tracked in #45.

## Correspondent filters and teacher subjects (1.2.0)

Observed on 2026-10-06 on one parent login in the owner's browser session; no
message was opened. The inbox filter panel loads `GET
/api/inbox/messages/senders` (`data`: integer `senderId`, `senderFirstName`,
`senderLastName`; one name part can be empty for institutional senders) and
applies `senderId=<id>` and `unreadOnly=1` to the ordinary inbox query. The
outbox panel loads `GET /api/outbox/messages/receivers` (`receiverId`,
`receiverFirstName`, `receiverLastName`) and applies `receiverId=<id>`. On
three senders and two receivers, each filter returned only that correspondent's
messages, in the ordinary page shape. `unreadOnly` was observed as an explicit
empty list only.

Every mailbox view also loads `GET /api/receivers/student-subjects` (`data`:
integer `teacherIdentifier` and `subject`). It held one row per teacher and
subject; 45 of 48 teacher identifiers matched `accountId` values of the
school-employee directory, and sender IDs share that account-ID space. The
library exposes these identifiers as information only. It does not turn them
into recipient references or merge them with directory results.

Not enabled: tags (`/api/tags`, empty) and custom recipient groups
(`/api/receivers/custom-groups`, empty). Tracked in #45.

## Date range filter

Observed on 2026-12-23 in the web mailbox, read-only and structure only (#152).
The filter fields "Data od" and "Data do" add `sDate=YYYY-MM-DD` and
`eDate=YYYY-MM-DD` to the ordinary list query. Without the filter, both
parameters are absent. With both dates set, messages on the two end days stay in.
The web mailbox sent `eDate` before `sDate` on the sent list.

| List | Date range | Both dates | One date alone |
| --- | --- | --- | --- |
| Received (`/api/inbox/messages`) | enabled | one parent and one student login | `sDate` and `eDate`, one parent login |
| Sent (`/api/outbox/messages`) | enabled | one parent login | assumed |
| Archived received (`/api/archive/inbox/messages`) | enabled | one parent login | assumed |
| Archived sent (`/api/archive/outbox/messages`) | refused | not tested | not tested |

"Assumed" means the library sends one date alone because the list takes the same
two parameters, but nobody has seen Librus answer it. The same holds for one date
alone on the received list of a student login.

Unknown, so refused with `UNSUPPORTED_CAPABILITY` before any request: the
archived sent list, and dates together with `senderId`, `receiverId` or
`unreadOnly`. How Librus answers an `sDate` later than `eDate` is also unknown;
the library refuses it as `INVALID_INPUT`. Which time zone Librus uses to
assign a message to a day was not established.
