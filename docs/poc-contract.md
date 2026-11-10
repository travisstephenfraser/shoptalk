# Desktop/backend contract — protocol 1 (wire shapes frozen)

> **Protocol 2 on the `web-app` branch (2026-11-09).** The backend now speaks protocol 2
> (`app/schemas.py` `PROTOCOL_VERSION = 2`): the bootstrap and the ready event carry
> `protocol_version: 2`, and a bootstrap with 1 (or 2.0, true, "2") is rejected. `AskRequest`
> gains optional `vehicle` and `job`; `AskResponse` gains `severity`, `vehicle`, `job`,
> `candidates`, `board` (a metadata-only pointer: `post_id`, `severity`, `status`, `identical`)
> and `debug`; `Source` gains `vehicle`, `system`, `section_body` and `citation_offset`. The
> stdin sidecar (`python -m app`) is otherwise unchanged. **The desktop host
> (`delightfully-desktop`) still sends protocol 1, so it cannot launch this backend until it
> bumps its bootstrap to 2 and accepts the new response fields.** The rest of this document
> describes protocol 1 as frozen; the web mode is described in `web-app.md`.

`app/schemas.py` is authoritative and unchanged from the foundation freeze.
This is the cold desktop worker's integration guide. Tasks 1–6 backend services
are now implemented; no runtime fake/demo fallback exists. Offline tests cover
all verdicts and cancellation. Live OpenRouter evidence is limited: exact Jev
identity, zero-call NONE and hazard QUOTED passed; the distinct Haiku alias smoke
returned a safe FAIL quote after blocked drafts, **not** a verified generated PASS.
See `verification.md` for provider identities, spend and unsupported dated profile.

## Host/bootstrap/lifetime

Linux x86-64 executable: `delightfully-backend` in the **complete PyInstaller
onedir**, with adjacent `_internal/`. Do not copy the executable alone. The build
manifest and verified artifact locations are in `docs/verification.md`.

Launch arguments (no secrets):

```
delightfully-backend --data-dir /absolute/writable/app-data [--model-path /absolute/ggml-base.en.bin] [--dotenv /absolute/development.env]
```

No cwd resources or implicit `.env` search. Leaving dotenv unselected (`None`) is allowed;
an explicitly selected missing, unreadable or non-UTF-8 dotenv is a sanitized
configuration/startup error (no readiness event or path/value echo). This deliberately
replaces the earlier missing-explicit-file-is-optional behavior. The optional model may be absent;
startup/health still work. No model aliases, implicit downloads, or keys in argv.
The host creates a fresh unpredictable 256-bit token (`64` lowercase hex digits)
and writes **one UTF-8 JSON line** to the private child stdin within ten seconds:

```json
{"protocol_version":1,"token":"<64 lowercase hex characters>","overrides":{"JEV_PROVIDER":"typesafe","CLAUDE_PROVIDER":"anthropic","TYPESAFE_API_KEY":"<session-only>","ANTHROPIC_API_KEY":"<session-only>","OPENROUTER_API_KEY":""}}
```

`protocol_version` and `token` are required; `overrides` defaults to `{}`. Unknown
bootstrap/override fields are rejected. Only those five setting names are allowed.
The line is at most 16,384 bytes excluding newline. Keep stdin open for parent
liveness. EOF (including before bootstrap) terminates the backend; normal host exit
also stops/reaps its owned process group. No further stdin commands are defined.
Configuration changes require an idle restart; the host retains unsent question text.
Never log bootstrap or echo validation errors containing rejected inputs.

Precedence: session overrides > process environment > explicitly named dotenv >
non-secret defaults. An explicit empty key clears an inherited key. Dotenv accepts
simple `NAME=value` lines and matching single/double quotes, with no interpolation
or shell evaluation. Unknown dotenv/environment variables are ignored. Packaged
host should clear inherited provider/key environment variables or supply all five
overrides to avoid unexpected developer settings. Secrets are excluded from settings
serialization/repr. Store no keys in frontend persistence.

Exactly one stdout event, after ASGI startup and socket binding:

```json
{"event":"ready","protocol_version":1,"port":49152}
```

`port` is a JSON integer (not boolean), 1–65535, assigned by the OS. The host
rejects other events/protocols/fields/ports, connects only to `127.0.0.1`, and never
accepts a JavaScript-supplied URL. Stdout has no other output. Failures go to generic
sanitized stderr with nonzero exit. No automatic restart loop. Binding is fixed
IPv4 loopback, never `0.0.0.0`; proxy headers, access logging, docs, OpenAPI, debug,
and CORS are disabled. FastAPI telemetry/automatic exporters are explicitly disabled.
On parent EOF shutdown cancels the active operation; a three-second process-exit
watchdog bounds native/transport hangs. Already submitted vendor calls may bill.

## HTTP

Every request (including health and unknown paths) requires exactly one header:
`Authorization: Bearer <session token>`. Do not expose this header/token to JS.
All UUIDs are UUID strings; generated host IDs should use UUID v4. Unknown JSON
fields fail validation. Text is trimmed, nonblank, and at most 4000 characters.
HTTP request bodies are bounded during receipt: 32 KiB normally; 2 MiB + 16 KiB
multipart envelope for `/transcribe`; the file itself is at most 2 MiB.

### `GET /healthz`

No input body. Current example (with no credentials/model):

```json
{"protocol_version":1,"index_ready":true,"providers":{"jev":{"provider":"typesafe","configured":false,"supported":true},"claude":{"provider":"anthropic","configured":false,"supported":true}},"voice":{"available":false,"model_present":false,"reason":"model_missing"},"operations":{"ask":true,"transcribe":true}}
```

`configured` means selected credential present, **not** vendor validation.
`supported` means known exact profile in configuration, **not** a live test.
`model_present` is a file existence check only, **not** successful loading.
`available` indicates a supplied file/binding eligible for lazy voice setup, not
speech accuracy or successful loading; first use checks the approved base.en hash
and a failure changes voice status without disabling typed input. `reason` enum
remains `not_implemented|model_missing|load_failed|ready`. `operations` indicates
implemented capabilities, not credentials or current idleness. The app-owned FTS
index is built atomically at startup; unrelated databases and request logs are
not rebuilt. Index identity includes corpus bytes and the explicit
`app.db.INDEX_VERSION` parser/schema version; missing/stale versions atomically
rebuild only the index, retaining chunk IDs for unchanged parsing. Bump that version
when parser/schema/tokenizer semantics change. Missing credentials still allow no-candidate NONE without vendor calls.

### `POST /ask`

```json
{"request_id":"650b795e-e657-42e7-9b35-2b24422a7ed9","text":"question text"}
```

Pipeline results use the frozen shape (HTTP 200); missing selected configuration
before any vendor stage uses the HTTP 503 error envelope. If a later generation
configuration failure follows a billed Jev pick, the result stays HTTP 200 ERROR
with `error.code=configuration_required` so known/unknown usage is not discarded.
Example of a required model failure, not a fake success:

```json
{"request_id":"650b795e-e657-42e7-9b35-2b24422a7ed9","heard":"question text","type":null,"verdict":"ERROR","answer":"","warnings":[],"sources":[],"citations":[],"timings_ms":{},"usage":[],"cancelled":false,"error":{"code":"internal_error","message":"Required model reply failed validation or transport."}}
```

Whole-job expansion is deliberately conservative: a task/procedure request must
positively name the selected document title's component/side terms. Other content
words must be in that title, its explicit vehicle, or a small fixed request
vocabulary. Unknown components or explicit vehicles return NONE, not a quoted
procedure for a related job. This fixed-corpus gate can reject valid paraphrases;
detail questions retain their ordinary fixed-source generation/check path.
A hazard classification cannot bypass side/job ambiguity when the selected chunk
is procedural rather than itself hazard-tagged. Actual hazard chunks retain verbatim
quotation and warnings. Generic "all vehicles" metadata is shop-wide, not a foreign
vehicle, and "the/my sedan" is not an explicit named vehicle; actual foreign names
and side/component guards remain enforced.

An exact valid text-only, uncited generated `NONE` returns NONE with billed usage,
not FAIL/verbatim fallback; malformed/non-text/citation-bearing replies do not
qualify for that sentinel. Exact served-model validation still runs first.

Required fields: `request_id`, `heard`, `type`, `verdict`, `answer`, `warnings`,
`sources`, `citations`, `timings_ms`, `usage`. `cancelled` defaults false, `error`
defaults null; responses serialize both. `type`: `train|task|step|hazard|other|null`.
`verdict`: `PASS|RERUN_PASS|QUOTED|FAIL|NONE|ERROR` (no cancelled success verdict).
Warnings are verbatim strings. Timing values are finite nonnegative milliseconds,
keyed by stage (unknown stages may be added; omit unmeasured values).

Source shape:

```json
{"chunk_id":"fictional-document#1","document":"fictional-document","section":"Example section","type":"step","text":"Verbatim source text.","synthetic":true,"provenance":null}
```

`synthetic` is mandatory. `provenance` is a source URL/description when known,
otherwise null; never infer real-world authority from a missing flag.

Citation shape (offsets into exact supplied source text; end exclusive):

```json
{"type":"char_location","source_id":"fictional-document#1","document_index":0,"document_title":"fictional-document#1","start_char_index":0,"end_char_index":21,"cited_text":"Verbatim source text."}
```

`document_index` is zero-based in the generation request, not an array position
chosen by the UI. `source_id` links to `sources[].chunk_id`. `document_title` may be
null. Preserve all offset/text fields. The pipeline checks exact supplied-text
ranges and numbers/units, then per-claim support/responsiveness. These checks are
conservative: numeric atoms/identifiers (e.g. `4.4`, `5W-30`, `M12`) must match
complete tokens parsed from the full original source, in each contributing block's
own cited evidence and in citation/quantity order. The supporting range must cover
the entire source atom and any unit supplied by the answer; a valid range starting
or ending inside a decimal, identifier or claimed unit cannot create a shorter
matching quantity. A bare atom may omit the source's unit when the answer omits it.
Supplied units must match exactly;
unsupported Unicode numeric/fraction/sign forms, uncovered digits and a fixed
spelled quantity/multiplier/ordinal denylist block before semantic verification.
Sentence, newline/list and semicolon boundaries count toward the two-claim cap;
native block boundaries alone do not split claims. Validated citation fields alone
are projected to wire citations; additive provider metadata is ignored, not trusted.
These checks may reject safe paraphrases or formatting and do not certify safety or defend
against all source steering. `FAIL` delivers only verbatim source, unconfirmed.

Usage shape:

```json
{"stage":"pick","provider":"typesafe","requested_model":"jev-1.13.0","served_model":null,"input_tokens":null,"output_tokens":null,"cost_usd":null,"cost_estimated":false}
```

Unknown model/usage/cost is **null**, never zero. Counts are nonnegative integers;
cost is finite nonnegative USD. Every submitted vendor attempt has a usage record,
known or null, including prior temporary attempts followed by invalid/cancelled/
deadline failures. An HTTP-200 `usage: []` is known zero vendor attempts for **any**
verdict, including ERROR/cancelled or configuration errors. It is not unknown cost.
Jev has a 3-second per-attempt ceiling and at most one retry for temporary failures;
that ceiling is distinct from the shared 12-second total deadline. Total expiration,
cancellation and invalid replies never retry into a later stage. Session totals must remain labelled incomplete if
any cost is unknown. `cost_estimated` explicitly distinguishes estimates.

### `POST /transcribe`

Multipart fields: `request_id` UUID text; `file` normalized WAV. Target format:
PCM16 little-endian, mono, 16 kHz, <=30 seconds, <=2 MiB. No other media formats.
The real adapter validates bytes in memory, lazily loads the explicit approved
base.en, retains it warm and passes float PCM to the pinned CPU binding. There
are **no vendor calls or persisted audio**. Result:

```json
{"request_id":"650b795e-e657-42e7-9b35-2b24422a7ed9","heard":"editable transcript","timings_ms":{"transcribe":1234.0},"cancelled":false}
```

Transcription must not implicitly ask a question: review/edit, then explicit Ask.
No human speech/microphone accuracy or cancellation claim follows from native
float-PCM feasibility. Missing/failed voice setup gives `configuration_required`;
malformed, empty/silent or native non-speech-marker output gives `invalid_input`.
A conforming synthetic WAV can exercise the boundary but is not speech evidence.

### `POST /cancel`

```json
{"request_id":"650b795e-e657-42e7-9b35-2b24422a7ed9"}
```

Response example (new UUID accepted before operation registration):

```json
{"request_id":"650b795e-e657-42e7-9b35-2b24422a7ed9","cancelled":true}
```

`cancelled=true` means that ID's cancellation was recorded, not that an already
submitted vendor request was reversed/refunded. **Updated semantics, unchanged
protocol-v1 fields:** an unknown UUID may now be reserved for cancellation before
`/ask` or `/transcribe` registers. Up to **1024 unmatched UUIDs** are retained in
process memory. Accepted reservations do not expire or evict each other; registration
consumes a slot and sets that operation's cancellation event before any model stage.
For otherwise accepted service entry, an early-cancelled Ask returns ERROR/
cancelled with no vendor usage; transcription returns the 409 `cancelled` envelope
without loading/invoking the native model. Existing busy/shutdown/replay rejections
still apply and never start work; consuming a reservation does not override them.
No operation/log row is created merely by a cancel reservation.

`cancelled=false` means no cancellation was accepted: the ID completed without a
previous accepted cancellation, pending capacity is full, or shutdown disallows a
new reservation. Existing/active accepted cancellations remain idempotently true,
even when capacity is full or after completion. Active cancellations do not consume
pending slots. Reservations/history are session-only and are lost on process exit;
previously used UUIDs remain non-replayable through the metadata log. Cancelling an
unrelated UUID may reserve only that UUID; it never cancels the active/different
operation. Callers must not treat a false response as accepted cancellation.
One ask/transcription shares a single busy lease. Cancelled/deadline-expired
output cannot run subsequent stages or become PASS. A late blocking worker may remain billable; its lease remains busy
until it finishes. Result finalization and its metadata row share the cancellation
lock. A cancellation accepted before that boundary suppresses success/content;
a new cancellation after final commit returns false, even if a late worker keeps
the busy lease. Previously accepted cancellations remain idempotently true. Ask
and transcription apply the same boundary; final checks preserve known usage.
Known usage is preserved, unknown cost remains null. A used
request UUID is rejected rather than replayed or writing a second metadata row.

### Stable error envelope

```json
{"error":{"code":"configuration_required","message":"Selected exact provider profile or credentials require configuration."}}
```

Codes/statuses: `unauthorized` 401; `invalid_input` 404/405 (unknown route/method),
422 (schema/audio), 413 (size), or
409 (used UUID);
`busy` 409; `configuration_required` 503; `not_available` 503; `internal_error`
500; `cancelled` 409 for transcription. Ask cancellation is an ERROR result with
`cancelled=true` and code `cancelled`, not a new success verdict. Messages are
sanitized and human-readable, not stable identifiers. Each valid operation UUID,
including busy/shutdown rejections, has one metadata-only log row; duplicate IDs
reuse their original record. Invalid unauthenticated/schema bodies are not logged.
Pipeline/model failures use `AskResponse.verdict=ERROR`, not success-shaped HTTP
errors. Never display unknown usage as zero or unconfirmed text as verified.

## Narrow native commands

Desktop owns `status`, `configure-and-restart`, `ask`, `transcribe`, `cancel` only.
Rust owns launch paths, token, loopback requests, credentials and child lifetime.
Frontend must not select arbitrary URLs, files, programs or launch arguments.
The health-only foundation and real-service artifact are distinct builds; consume
the final application artifact from verification.md. GUI/microphone evidence is a
separate gate. Keep the synthetic/experimental and not-safety-certification notice.
