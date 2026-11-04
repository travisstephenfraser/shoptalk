# Backend technical guide — `uv-fastapi`

[Back to the teammate introduction](../README.md) · [Historical research record](historical-readme.md)

Technical status, setup, provider configuration and limitations moved from the
branch README on 2026-10-29. Commands below run from the repository root;
builds, downloads and paid calls still require separate authorization.

## macOS packaging preparation — 2026-11-04

Native **Darwin/arm64** packaging is now accepted alongside Linux/x86_64 by
`scripts/package_backend.py`. This is source/test preparation on Linux, **not an
executed Mac build**. `packaging/backend.spec` selects arm64/ad-hoc signing on
macOS and collects native dylibs. New Mac manifests retain relative internal
symlinks separately from regular-file hashes so Python framework layouts survive.
Absolute, escaping, dangling and cyclic links are rejected; legacy Linux hashes
remain consumable. Existing output directories are refused instead of reused.

The separate desktop repository's manual Actions workflow checks out an explicitly
selected backend commit, runs the locked offline suite and builds the backend on
an arm64 Mac before staging it. Full instructions:
`../delightfully-desktop/docs/macos-build.md` (from this repository root).
The user subsequently requested local macOS-only commits. Source revisions must
still be published separately with proper authorization; no push/Actions dispatch
is included. Earlier citation runtime/test changes and detailed investigation
notes remain unstaged. No model, credentials,
recording, database or evaluation payload is intentionally added to packaging.
The original r9/r10 artifacts and staged Linux backend are not rebuilt/restaged.

The workflow's `.app`/DMG is for ad-hoc-signed testing, not a notarized release.
Native compilation/packaging/runtime, GUI/microphone, live generated citations and
release/legal gates remain open. Existing credit/citation investigation and paid
call restrictions are unchanged; newer detailed local investigation notes are not
included in the macOS-only commit. Fresh offline evidence is in the single
[handoff](HANDOFF.md); do not relabel historical counts as current Mac results.

## Current local desktop POC backend (verified 2026-10-29, `uv-fastapi`)

The original Opus fixes are preserved in backend commit **`1267f61`** and desktop
**`f7aa167`**. Native GPT-6.1-sol independent source review subsequently completed
with **BLOCK**: valid mid-token citation ranges still bypassed the numeric gate,
and desktop README named superseded artifact hashes. The user requested fixes;
the bounded **user-requested local follow-up commit** now checks complete full-source
tokens, with the desktop README corrected in sibling commit `deab74f`. Fresh
pre-commit offline verification: **198 backend tests (21.261 s, no skips)**;
focused tests and configured Python diagnostics also pass.
No new independent acceptance is claimed.

Complete immutable **application r9** remains the prior verified artifact integrated
in the desktop package; **it does not contain this citation-boundary follow-up**.
Neither artifact was rebuilt or changed. Protocol-v1 fields, exact model profiles
and research material are unchanged. Prior desktop/native/extracted-package checks
remain historical evidence, not verification of the new backend source. Exact
review findings, commands, artifact identities and external gates:
[`docs/verification.md`](verification.md).

Implemented: locked uv dependencies; authenticated loopback sidecar; real SQLite
FTS5 → validated Jev pick → verbatim hazard/whole-job quote or cited generation →
deterministic/semantic checks; lazy local CPU base.en WAV transcription; bounded
single-operation cancellation/deadlines; privacy-safe metadata-only logs. **No
runtime fake provider/fallback. All corpus values are invented**, not maintenance
guidance or safety certification.

- Contract/types: [`docs/poc-contract.md`](poc-contract.md), `app/schemas.py`
  (unchanged wire authority).
- Current resume/permissions and original research gates: [`docs/HANDOFF.md`](HANDOFF.md).
- Complete r9 manifest:
  `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/manifest.json`.

```bash
uv sync --locked --python /home/ktsg/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13 --group build
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
# Use a NEW outside-checkout output revision, never overwrite r9 or older bundles:
uv run --locked --group build python scripts/package_backend.py --output /absolute/new/output
```

Launch through the desktop host/private stdin bootstrap, with an explicit writable
`--data-dir` and optional absolute `--model-path`. Copy the **whole onedir** including
`_internal/`, never the executable alone. Resources are cwd-independent and can be
read-only; models, index and logs remain outside the install. Missing voice setup
leaves typed entry usable. Transcription requires review/edit then a separate Ask.

### Corrected conservative behavior

Numeric checking now compares complete numbers/identifiers (`4.4`, `5W-30`, `M12`),
not decimal/code fragments. Tokens are parsed in the **full original source**;
a supporting citation must cover the complete atom and any claimed unit, so slicing
inside `4.4`, `M12` or `ft-lb` cannot create a shorter matching value. Each contributing
native block must supply its own supporting citation. Unsupported Unicode/fraction forms, uncovered digits and
spelled quantities/multipliers/ordinals block; newline/list/semicolon claims count
against the two-claim limit. These finite conservative rules can refuse valid
paraphrases/formatting; they are not comprehensive language or safety recognition.
Validated required citation fields alone reach the wire; extra provider metadata
cannot turn a checked answer into a wire validation failure.

Jev's per-attempt ceiling can trigger exactly one temporary retry within the same
12-second budget. True cancellation/deadline/invalid replies do not retry into
success; every submitted attempt retains known-or-null usage. HTTP-200 empty usage
means zero vendor attempts, regardless of verdict. Hazard typing no longer bypasses
ambiguity for procedural chunks. Shop-wide metadata and “the/my sedan” avoid false
foreign-vehicle mismatches; actual foreign/side and positive whole-job binding
checks remain. A valid exact generated NONE returns NONE, not FAIL quotation.

Result/log finalization shares the service cancellation lock: accepted cancellation
cannot deliver/log PASS. New cancellation after final commit returns false;
previously accepted cancellation stays true. Unknown UUID reservations remain
1024 unmatched/session-only/no expiry or eviction. The lease remains busy for late
workers; cancelling cannot refund submitted calls. Index identity includes corpus
hash plus parser/schema version, rebuilding only the owned index. Authenticated
404/405 use the sanitized envelope. Leaving dotenv unselected (`None`) is allowed; **an explicitly
selected missing/unreadable dotenv now fails safely**, rather than being ignored.

### Provider configuration / external gates

Session overrides > environment > explicit `--dotenv` > defaults. No implicit cwd
search, frontend key persistence, secret argv or raw question/draft/audio logging.
Never read/print development `.env`; use `.env.example` for names. Explicit choices:

| Stage | Provider | Request model | Expected served model |
| --- | --- | --- | --- |
| Pick/verify | `typesafe` (default) | `jev-1.13.0` | `jev-1.13.0` |
| Pick/verify | `openrouter` | `typesafe/jev-1.13` | `typesafe/jev-1.13-20260917` |
| Generate | `anthropic` (default) | `claude-haiku-5-5` | `claude-haiku-5-5` |
| Generate | `openrouter` | `anthropic/claude-haiku-5.5` | `anthropic/claude-haiku-5.5` |

Set `JEV_PROVIDER=typesafe|openrouter`, `CLAUDE_PROVIDER=anthropic|openrouter`, and
the selected key. A key alone never switches providers. Direct Jev stays pinned;
all replies pass exact-model/probability validation before interpretation.
OpenRouter uses native citations/Anthropic-only routing, no fallback or ID
normalization. The selected Haiku alias is deliberately mutable, not the previously
rejected dated profile or an automatic substitution.

**Zero new application/vendor calls/evals** in this fix pass. Historical spending
remains USD **0.000413734 / six attempts / USD 0.06 reservation**; paid calls stay
stopped. Historical exact OpenRouter Jev/NONE/hazard evidence does not establish
live generated PASS: the prior normal run returned FAIL and never reached the
verifier. Its historical cause remains unknown; offline fixes do not close it.

R9 read-only outside-checkout/empty-key smokes and approved-model **synthetic PCM**
cold/warm non-speech rejection pass with ready-only stdout. This is Linux headless
backend evidence, not speech accuracy. Supervisor also verified the complete r9
read-only desktop extraction, including real compiled Rust-host model/no-model
lifecycle and ready-only stdout. No physical GUI,
Tauri IPC, mic/human-speech, macOS/Metal, other-Linux portability, live compatibility,
legal/release or human research acceptance is claimed. Original synthetic/small/
single-author [research results](historical-readme.md#milestone-1-results)
remain historical and unchanged.
