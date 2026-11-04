# Backend verification

## User-requested local macOS commits — 2026-11-04

After preparation, the user requested “draft commit message and commit”. The
backend macOS-only commit has parent
`3f7ee41133906f2d08b2b119f457e57a2d33546b`, on `uv-fastapi`; desktop's separate
commit has parent `2791ffc249f3370ba070090ad7e71f72c38d6060`, on `poc`.
Only macOS source/test/documentation changes are staged. Earlier citation runtime/
test edits and detailed investigation/pause notes in HANDOFF/backend-guide remain
unstaged; their working-tree content is preserved. No branch switch or history
rewrite. The newer local notes are not silently included in this macOS-only commit.

Fresh pre-commit verification used `git checkout-index --all --prefix=<temporary>/`
to materialize the **exact staged backend source**, without credentials, models or
working-tree-only diagnostics. The existing `.venv/bin/python` was used from that
snapshot, with app import-path identity checked:

- Staged snapshot: `python -W error::ResourceWarning -m unittest discover -s tests
  -t .` → **204 tests / 21.833 s / OK**, no skips.
- Working tree, same full command → **205 / 22.405 s / OK**, no skips. The extra
  test is part of the earlier unstaged citation diagnostics, not this commit.
- Ruff check/format and Ty CLI on the packaging script/new test pass.
- Desktop repeat: Svelte check **0 errors/warnings**, **73 Vitest + 12 Node
  script groups**, **35 unique Rust tests**, Clippy and fmt all pass using the
  existing offline diagnostic target directory and staged Linux r10.

The 205-test preparation records below describe that earlier **working-tree**
checkpoint, not the macOS-only committed snapshot. No runtime source changed
between the fresh checks and commit. Local commits do not establish a macOS build,
GUI/audio/live-provider success, independent acceptance or legal/research closure.
No push, Actions dispatch, release/backend rebuild or new vendor call is included.

## macOS arm64 packaging preparation — 2026-11-04

User selected full desktop app/DMG, Apple Silicon and GitHub Actions, then approved
inline source/CI preparation in both existing checkouts, uncommitted. Backend
`uv-fastapi` remains at `3f7ee41133906f2d08b2b119f457e57a2d33546b`; existing
pipeline/citation diagnostic edits are preserved. This task changes packaging,
regression tests and current documentation, not application/model/protocol behavior.
The paused Linux r10 desktop delivery is not resumed.

| Fresh command/check | Actual Linux result |
| --- | --- |
| `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` before changes | **199 / 22.554 s / OK**, no skips |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_package_backend` before packaging changes | **RED: 6 tests / 10 failures**, missing target/inventory and unsafe output reuse |
| Same focused command after implementation | **6 / OK**; regular-file hashes, framework links, invalid hosts/links and output collision controls |
| Self-review ancestor-directory-cycle fixtures in backend/staging/final-package verifier | Each reproduced **1 expected RED failure**; guards added, all focused suites GREEN |
| Full warnings-as-errors suite, final | **205 / 22.765 s / OK**, no skips |
| `ruff check scripts/package_backend.py tests/test_package_backend.py`; `ruff format --check ...`; `ty check ... --python .venv/bin/python` | All pass after correcting initial formatting/callable-narrowing findings |
| Configured Ruff/Ty LSP, same two files | **0 diagnostics** |
| New `bundle_inventory(..., preserve_links=False)` against immutable existing r10 | Exact **240 legacy file hashes**, no mutation or rebuild |
| Desktop existing staged r10 manifest/all-file rehash | SHA256 **446cb92191a2f3a72d817e762a02730b08b66016283393c46f3ac0abc2b80629**, **240/240** unchanged |
| Both repositories' `git diff --check`, ref/index checks | Clean whitespace; no branch/HEAD changes, no staged files |

Desktop local evidence: **73 Vitest + 12 Node script groups** pass; one group
executes **6 Python artifact/integrity fixtures**. Svelte check 0 errors/warnings;
**31 default Rust + 5 feature-lib tests, one shared = 35 unique**, all pass against
existing staged Linux r10, with Clippy/fmt passing. Desktop Python LSP has no
errors/warnings (two cleanup-flow hints); changed Rust test LSP has zero diagnostics.
These are Linux checks, not native macOS compilation or acceptance.

Native macOS packaging now has a separate file/link inventory and explicit arm64
spec. The desktop manual workflow uses a full backend SHA, read-only private
checkout, pinned tools and locked dependencies. It is designed to mount the final
DMG read-only and validate all backend resources, signatures/architectures, empty-key
backend/native lifecycle and archive equality. **No Actions job or macOS build has
run here.** Ad-hoc signing is not notarization. GUI/mic/human speech, live generated
PASS, macOS 14 execution, independent review and release/legal gates remain open.
Only author self-review was performed; no subagents were authorized/launched.

Workflow YAML/basic manual-trigger/permissions/action-pin structure and embedded
Bash syntax were checked. macOS keys exist in the installed Tauri schema and the
plist parses; full JSON Schema validation and actionlint were unavailable, not
inferred. One LSP request spanning both repos was rejected for its workspace root;
it was rerun separately per repository with the results above. No local installs,
model downloads/inference, credentials/held-out/audio inspection, external
vendor/evaluation calls, artifact rebuild/restage/install/restart, commit/push or
workflow dispatch. All old paid-call scopes remain exhausted.

Guide: sibling desktop `docs/macos-build.md`; plan/ignored local evidence under
its `docs/superpowers/plans/2026-11-04-macos-arm64-actions-build.md` and
`.superpowers/sdd/2026-11-04-macos-arm64-actions-build/`.

---

# Historical backend citation-boundary follow-up — 2026-10-29

## User-requested local follow-up commits — 2026-10-29

After reviewing the drafted backend/desktop messages, the user requested “make
commits”. Desktop documentation commit:
**`deab74f7a1f4ccb3b7b1950cbf9dd0bad7f8976f`**, parent
`f7aa167bf95bc733b49cedb931280c385f2d528a`. The backend follow-up commit containing
this document has parent `1267f61edca5ec2b45f6a2faa2bd66cc5a9014d3`; resolve its
exact ID with `git log -1`. Both earlier fix commits and original commits remain.

Fresh pre-commit repeat: `.venv/bin/python -W error::ResourceWarning -m unittest
discover -s tests -t .` → **198 tests / 21.261 s / OK**, no skips. Ruff check,
format check and Ty check on all three changed Python files passed, as did both
repositories' diff checks. No production code changed after those checks. Desktop
suites/builds were not repeated for documentation-only changes. Local commits do
not imply new independent acceptance, artifact rebuild, live call, deployment or
research closure; no push is authorized/performed. Historical uncommitted-state
statements below refer to pre-commit checkpoints.

## Independent review outcome and user-authorized follow-up

Native GPT-6.1-sol independently reviewed backend `1267f61` and desktop `f7aa167`
with **BLOCK**: surviving B-P1-1/B-P2-4 allowed valid mid-token citation ranges to
launder decimal/code fragments; desktop README's purported final hashes/count
named the pre-exit-correction build (P2). The reviewer supported the final desktop
exit policy by source/regression inspection, not GUI execution. Its read-only tools
could not run Git/tests; complete committed diffs and clean ref/parent/status
snapshots were supplied by the supervisor. Full report:
`/home/ktsg/.pi/agent/sessions/--home-ktsg-school-cs160-final-project-cs160-delightfully-ai--/subagent-artifacts/outputs/1a70417a-27f8-4483-9253-892577e3c6b4/reviews/gpt-6.1-sol-final-committed-opus-fixes-review.md`.

The user then requested “apply fixes”, followed by the drafted local commits
recorded above. This inline follow-up preserves backend `1267f61`, desktop
`f7aa167`, their parents and both branches. No delegation, push, dependency/model/
browser download, artifact rebuild/staging, live application/provider/eval call or
billing change. Credentials/held-out/real worker material were not accessed.
Historical application spending is unchanged.

### P1 correction / regression evidence

`app/checks.py` now parses numeric/identifier tokens in the full original supplied
source, not joined citation slices. A supporting citation must cover the complete
source atom and, if the answer supplies a unit, that complete unit. A bare atom may
omit the source unit. Each native block still supplies its own complete evidence;
citation order, exact range/text checks, wire fields and conservative grammar stay
unchanged. Separate partial citations cannot assemble a new atom/unit.

New regressions:
- `tests.test_checks.AnswerChecksTests.test_citation_slices_cannot_create_numeric_or_identifier_atoms`:
  eight valid partial ranges covering decimal suffix/prefix, code suffix/prefix,
  sign stripping and unit truncation must block.
- `test_narrow_citations_covering_complete_source_quantities_still_pass`: six
  complete narrow-citation/bare-atom controls pass.
- `test_each_native_block_must_cite_the_complete_source_quantity`: split native
  answer controls pass only with complete evidence in every contributing block;
  partial citations cannot borrow from another block or combine fragments.
- `tests.test_pipeline.PipelineTests.test_mid_token_citation_is_blocked_before_semantic_verification`:
  real pipeline/FTS/logging with in-memory fake providers, two blocked drafts,
  FAIL/verbatim fictional 7.9 source, no verifier submission, all usage retained.

| Fresh command/check | Actual result |
| --- | --- |
| `.venv/bin/python` version / in-memory FTS5 check | CPython 3.13.15, SQLite 3.53.1, FTS5 available |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline.PipelineTests.test_mid_token_citation_is_blocked_before_semantic_verification` before runtime fix | **RED: 18 tests, 9 failures** (eight slice subcases and pipeline PASS instead of FAIL), no errors |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline` after runtime fix | **44 tests / 0.742 s / OK** |
| `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` | **198 tests / 21.540 s / OK**, no skips; final post-format repeat **198 / 21.791 s / OK**, no skips |
| Configured Ruff/Ty LSP on `app/checks.py`, `tests/test_checks.py`, `tests/test_pipeline.py` | Ruff 0 diagnostics; Ty 0 errors/warnings, six unused-fixture-parameter hints |

Final commands `ruff check app/checks.py tests/test_checks.py tests/test_pipeline.py`,
`ruff format --check app/checks.py tests/test_checks.py tests/test_pipeline.py` and
`ty check app/checks.py tests/test_checks.py tests/test_pipeline.py --python .venv/bin/python`
all pass. Both repositories' `git diff --check` pass. Initial formatting check
identified two wrapping changes, applied before the final full suite and LSP repeat.
Offline tests use only in-memory/loopback fakes and
disposable data; no live application/provider smoke or model inference was run.
Desktop README P2 is documentation-only: corrected to the final supervisor deb
`afc31560b28955e037312ca6071d51d735c4c0ce05769ad5c95f49a7a787e76f`, build manifest
`e062e7b98b16bd6d2ccfd1bf7aa13d293549d282f5ffc0f6f9a3c22f9bdb65e7` and **35 unique
Rust tests**. Desktop suites/builds were not rerun for prose changes.

**Verification boundary:** this source correction is not in immutable **r9** or
the existing desktop package. They remain untouched prior artifacts; no new
packaged, live-provider, GUI/mic/speech/window-close, platform, legal or research
acceptance. Fresh independent review of the follow-up is not run/claimed. Earlier
“all original findings closed” and “review outstanding” text below describes the
pre-review checkpoints and does not supersede this outcome.

---

# Historical r9 supervisor verification (2026-10-29)

## User-requested local fix commits — 2026-10-29

After reviewing the two drafted messages, the user explicitly requested local
commits. Desktop fix commit: **`f7aa167bf95bc733b49cedb931280c385f2d528a`**, parent
`60108f9ee4b261cab11bf90650183f2c1077544d`. The backend fix commit containing this
document has parent `fb8808a5c2580b05eebc2854970131fdd7146c18`; resolve its exact ID
with `git log -1`. Source/tests/setup/docs/plan are tracked; keys/models/audio/DBs/
build artifacts remain ignored. No push, deployment or independent acceptance.
Earlier unstaged/uncommitted/index-empty statements below describe verification
checkpoints, not a direction to undo the user-requested commits.

Fresh pre-commit repeat: `uv run --locked python -W error::ResourceWarning -m unittest
discover -s tests -t .` → **194 tests / 21.141 s / OK**, no skips. Desktop full
`pnpm check`, `pnpm test` (**54 Vitest + 5 script**), `pnpm test:native` plus desktop-
feature Rust tests (**35 unique**), `pnpm test:host`, and existing-Chromium
`pnpm test:e2e` (**4 browser/mock tests**) passed again. No production code changed
after those runs. Temporary repeat logs: `/tmp/delightfully-opus-commit-20261029/`.
Final independent review and external gates remain outstanding after the commits.

## Final supervisor checks / honest review limitation

All original backend findings have the implementation/regression mapping below.
The verification checkpoint was unstaged/uncommitted on `uv-fastapi` at `fb8808a`;
subsequent user-requested local fix commits are recorded above. Both original
commits and source paths are preserved. No application/eval calls, model/browser
downloads, global installs, commits or pushes occurred.

Fresh supervisor evidence on 2026-10-29:

| Command/check | Result |
| --- | --- |
| `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` | **194 tests / 21.871 s / OK**, no skips |
| Configured Ruff/Ty LSP on 16 changed Python files | No errors/warnings; Ruff 0 diagnostics, Ty 21 hints |
| `scripts/verify_packaged_backend.py` against immutable read-only r9 | PASS: empty keys, index/NONE/errors, early cancel, separate data/log privacy, no Python on child PATH, EOF/closed port |
| Desktop `pnpm check`, `pnpm test`, `pnpm test:native`, desktop-feature `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --features desktop --lib`, `pnpm test:host` | PASS: **54 Vitest + 5 script tests; 31 default Rust + 4 additional feature-only = 35 unique Rust**, real compiled Rust host |
| Existing-Chromium `pnpm test:e2e`; Rust fmt/Clippy | **4 browser/mock E2Es**, clean checks; screenshot inspected as DEMO, not native speech proof |
| `CARGO_NET_OFFLINE=true pnpm tauri build -- --locked`; `pnpm manifest:build` | Rebuilt final Linux release/deb including complete r9; package identity below supersedes worker desktop hashes |
| Fresh extraction/read-only install + `scripts/verify_native_host.py` default and `--model-path /home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin` | Both normal stop and parent SIGKILL/EOF pass; default five/model seven metadata-only rows, synthetic cold/warm/silence rejected, ready-only stdout, unrelated DB preserved |
| Independent complete source/staged/extracted resource and bytecode proof | All **240 backend paths + manifest**, **878 notices**, **50 public build inputs** match; all **16 app modules + __main__** code objects match current source; exact Tauri package-marker-only ELF difference |

Final backend r9 manifest/entry remain `2afdb73a881908f5f97e0bd21c9b299bcb52f9877b0eed07a7924a4345d0e355`
/ `19f94bef4d3b35a2144030a3f10bc9c2b11bc6f8b3a55b831046ea766a616a99`.
Final desktop deb SHA256 **`afc31560b28955e037312ca6071d51d735c4c0ce05769ad5c95f49a7a787e76f`**;
build manifest **`e062e7b98b16bd6d2ccfd1bf7aa13d293549d282f5ffc0f6f9a3c22f9bdb65e7`**.

Supervisor source inspection found a follow-up desktop exit bug in the proposed
cleanup fix: `AppHandle.exit(0)` triggers another ExitRequested, but the handler
prevented that event too. A behavior-preserving policy extraction reproduced the
problem: `completed_cleanup_allows_the_follow_up_exit_request` failed with
WaitForCleanup instead of Allow. The correction uses an atomic cleanup-complete
signal; duplicates wait during cleanup, then the follow-up exit is allowed. Focused
RED→GREEN, all suites/Clippy, final rebuild and new extracted-resource/model proofs
passed. This is source/unit/build evidence, not an executed GUI/window-close claim.

**No final fresh independent review ran.** The attempted Opus HIGH gate failed
HTTP402 (65,536 reserved output tokens versus 63,828 remaining allowance). The user
approved a different reviewer, but the resumed tool set exposes no native subagent
tool. No alternate CLI or billing/key change was attempted. Supervisor self-review
and execution evidence are weaker than fresh-context review; that one gate remains
open and is not silently marked complete. GUI/Tauri IPC/microphone/human speech,
macOS/portability, historical live FAIL/verifier compatibility, legal notices and
original research remain external gates.

Configured Rust LSP was also attempted on the final `lib.rs`/`permissions.rs`:
`rust-analyzer` exited before initialization (active toolchain component missing;
mise fallback-shim recursion). Install the appropriate rust-analyzer component or
update the server command in `pi-lsp.json` to a working binary. No installation/
configuration change was made. Rust CLI build/test/Clippy results above are not
relabelled as successful LSP diagnostics.

Fresh supervisor logs/proofs are temporary under
`/tmp/delightfully-opus-final-20261029/` (final extraction under `rebuilt/`), not
completion authority. Older `/tmp` worker helpers were absent on this resume;
current checks were reconstructed and rerun rather than trusting those files.

## Worker implementation evidence — 2026-10-28 checkpoint

User explicitly resumed the saved `2026-10-28-opus-adversarial-fixes.md` plan.
This section supersedes historical r7/current/commit assertions below, not the
research record. Sole backend writer: Tasks 1–3 and backend Task 5 packaging only.
**New fixes are unstaged/uncommitted; independent reviewer/supervisor acceptance
is pending.** Backend stays `uv-fastapi` at
`fb8808a5c2580b05eebc2854970131fdd7146c18`. HANDOFF and the fix plan were not edited
by this writer; neither was the desktop repository. No branch/history/staging/
commit/push/deploy, extra download/framework/global install, model/profile/corpus/
prompt/research tuning, credential/held-out/real-worker-material access or external
application/vendor/eval calls. Historical USD 0.000413734 / six calls / USD 0.06
reservation is unchanged; paid calls remain stopped.

## Findings → corrected behavior / regression evidence

| Backend review ID | Implementation and source-named tests |
| --- | --- |
| **B-P1-1** | `checks.NUMBER` parses complete numeric/identifier atoms, comparing token equality instead of substring boundaries. `test_exact_numeric_identifier_tokens_and_unsupported_forms` covers 4 vs 4.4, 9 vs 7.9, 30 vs 5W-30; pipeline/native HTTP decimal-fragment tests block before verifier. Exact numeric/code controls and split-block/no-evidence-borrowing controls pass. |
| **B-P2-1** | Project only validated citation wire fields. `test_additive_citation_metadata_is_not_a_wire_field` and real Messages `test_real_messages_additive_citation_metadata_is_projected` reach PASS with `file_id:null`. Existing required title/index/range/text defect tests remain blocking. |
| **B-P2-2** | `CeilingExceeded` distinguishes per-attempt ceiling from total budget expiration. Jev owns its bounded calls (removed racing outer timer); exactly one temporary retry, total/cancel/invalid never retry into success. `test_attempt_timeout_retries_once_within_total_budget` uses actual loopback delayed response, and `test_budget_total_expiration_and_cancellation_forbid_retry` exercises actual budget exhaustion/cancel. |
| **B-P2-3** | Non-hazard procedural picks pass ambiguity before hazard-classification quotation. `test_hazard_classification_does_not_bypass_side_ambiguity`; existing actual-hazard quote/warning controls retained. |
| **B-P2-4** | Complete M12/M-12/X.Y-58/5W-30 codes, Unicode numeric/fraction/sign and uncovered-digit refusal, finite multiplier/ordinal denylist. Exact/split-code controls and `test_every_ascii_digit_requires_a_supported_complete_token`, `test_hyphenated_identifier_cannot_be_seen_as_bare_quantity`, `test_unsupported_numeric_punctuation_does_not_hide_sign_or_fraction`. |
| **B-P3-1** | Pipeline/services share the finalization lock; commit result and one metadata row together. Accepted pre-final cancel clears success/content, preserves usage; new post-final cancel returns false, even with a busy late-worker lease. `test_cancel_and_final_log_have_one_linearization_boundary` covers Ask/transcription; `test_late_cancel_during_final_citation_build_cannot_log_or_deliver_pass` reproduces cancel after last model/budget check. Final transcription cancel/deadline and existing one-row/replay/busy isolation tests pass. No generic workflow framework added. |
| **B-P3-2** | Jev attaches actual submitted attempt counts to Invalid/Stopped as well as transport failures. Pipeline retains every prior null-cost placeholder and any known final usage. `test_all_jev_attempts_retained_on_invalid_or_stopped_second_attempt`, actual loopback `test_loopback_temporary_then_malformed_reply_retains_both_attempts`, existing/new known-cost cancellation controls. |
| **B-P3-3** | Ignore generic all/vehicles metadata as foreign names, distinguish determiner+sedan from named vehicles, allow shop-wide vehicle context. `test_generic_vehicle_words_do_not_override_actual_context`; explicit foreign/side and positive whole-job guards remain covered. |
| **B-P3-4** | Newline/list/semicolon boundaries count claims, native block boundaries alone do not. `test_newline_list_and_semicolon_bound_claims`; existing real native split-claim/evidence tests remain green. |
| **B-P3-5: generated NONE** | Exact valid text-only uncited NONE returns NONE with usage, not FAIL quote. `test_literal_valid_generation_none_is_not_failed_quote` includes malformed/non-text/invalid-citation negative controls; exact model validation remains before sentinel handling. |
| **B-P3-5: 404/405** | Authenticated route/method failures use existing sanitized `invalid_input` envelope, preserving HTTP status and protocol fields. `test_authenticated_unknown_route_and_method_use_sanitized_envelope`; unauthenticated requests still 401 before parsing. |
| **B-P3-5: explicit dotenv** | Intentionally changed old test/contract: None remains optional/no cwd search, but explicit missing/unreadable/non-UTF-8 selection safely errors. `test_explicit_missing_unreadable_or_invalid_encoding_dotenv_errors_safely` and actual subprocess `test_explicit_missing_dotenv_never_emits_ready_or_private_path`. |
| **B-P3-5: stale index** | `app.db.INDEX_VERSION` parser/schema identity plus corpus hash; missing/stale identity rebuilds only index. `test_parser_schema_identity_invalidates_only_owned_index` covers legacy schema, stale and bumped versions, logs/unrelated DB byte preservation, stable chunk IDs and valid-version reuse. |

Intentional conservative limits: this is a finite numeric grammar/word denylist and
fixed-corpus context guard, not arbitrary natural-language/vehicle recognition.
Unsupported forms may refuse safe paraphrases. Semicolon/newline/list claims may
increase false refusals. Existing model pin, probability thresholds, exact citation
ranges/text, numeric per-block isolation, one regeneration and metadata privacy
remain unchanged. Protocol-v1 `app/schemas.py` bytes are unchanged. Empty HTTP-200
usage means **zero vendor attempts for any verdict**, not unknown cost; every
submitted vendor attempt has known-or-null usage. Unknown-ID cancellation remains
1024 unmatched/session-only/no expiry/eviction, no row merely for reservation.

## Exact commands / actual outcomes

Commands used the existing locked `.venv` CPython **3.13.15**, SQLite **3.53.1** FTS5;
no dependency installation needed. Full offline tests have no skips. Evidence logs
and temporary diagnostic/integrity scripts:
`/tmp/delightfully-opus-fixes-20261028/backend/` (supporting evidence, not durable
authority). The final report lists complete new test names and command outcomes.

| Exact command/check | Result |
| --- | --- |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline tests.test_pipeline_native_citations` before Task 1 fix | Intentional RED: 38 tests, 15 failures; GREEN same 38 / 4.041 s. |
| `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` after Task 1 | 173 / 20.297 s, OK. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_jev tests.test_pipeline tests.test_services tests.test_operations` before Task 2 | Intentional RED: 60 tests, 7 failures + 1 error; GREEN 60 / 3.030 s. |
| Same full suite after Task 2 | 181 / 19.021 s, OK. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_config tests.test_server tests.test_pipeline tests.test_sidecar` before Task 3 | Intentional RED: 52 tests, 4 failures; GREEN 52 / 1.775 s. |
| Same full suite after Task 3 | 185 / 18.237 s, OK. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_services` additional same-scope edge RED/GREEN | RED: 24 tests, 3 failures (Unicode minus, decimal comma, final transcription deadline); GREEN 24 / 0.272 s. |
| `.venv/bin/python -m unittest tests.test_checks` uncovered-digit/spelled-form RED; warnings-as-errors repeat GREEN | RED: 13 tests, 6 failures; GREEN 13 / 0.003 s. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_jev tests.test_pipeline tests.test_pipeline_native_citations` expanded actual-HTTP coverage | 59 / 8.301 s, OK. |
| Same full suite before initial r8 build | 193 / 20.905 s, OK. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks` final source-review identifier edge | Intentional RED: 14 tests, 3 failures; M-58/X.Y-58 could borrow bare 58, bare 12 could borrow M-12. |
| `.venv/bin/python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline tests.test_pipeline_native_citations` after complete identifier correction | 49 / 5.615 s, OK. |
| `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -t .` final pre-r9 | **194 / 20.951 s, OK, no skips** (+25 net tests vs committed 169; one old dotenv test deliberately renamed/replaced). |
| `ruff check` and `ruff format --check` on the 16 changed Python files | Final clean. Initial lint findings (import/loop binding/nested-with/unused temp var) corrected; no suppressed diagnostics. |
| `ty check` on the 16 changed Python files `--python .venv/bin/python` | Final clean. Initial test-fixture inference errors corrected with explicit fixture types. Existing `db.parse_doc` heterogeneous builder error reproduced on pristine HEAD, then fixed with runtime-neutral `chunks: list[dict]` annotation in the already touched parser/version file. |
| `.venv/bin/python -W error::ResourceWarning /tmp/delightfully-opus-fixes-20261028/backend/check_lsp.py` | Actual Ruff/Ty LSP initialize/didOpen/pull/shutdown, 16 files each: zero errors/warnings; Ruff 0 diagnostics, Ty 21 severity-4 hints. Initial run exposed the same pre-existing db type error; final run clean after annotation. CLI checks are not relabelled LSP evidence. |
| `.venv/bin/python scripts/package_backend.py --output /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9` guarded by output nonexistence | PASS; complete new onedir. Prior r8 was built/smoked before finding the remaining hyphenated-code edge; it is read-only/superseded, never overwritten. |
| `chmod -R a-w /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9` | PASS, whole build root read-only. |
| `.venv/bin/python -W error::ResourceWarning scripts/verify_packaged_backend.py /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/dist/delightfully-backend/delightfully-backend` | PASS, empty credentials/unrelated cwd/no Python on PATH/trap dotenv/auth/index/NONE/errors/cancel/log privacy/EOF/ready-only stdout. |
| Same smoke command plus `--model-path /home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin` | PASS, real approved local CPU model, synthetic DC PCM only: cold/warm **422/non-speech/no transcript, 1036.4/880.9 ms**; stdout remains ready-only. |
| `.venv/bin/python -W error::ResourceWarning /tmp/delightfully-opus-fixes-20261028/backend/verify_r9.py` | PASS: all 240 manifest paths/hash/read-only states, exact bundled corpus/prompts, 16 app modules plus __main__ code-object identity vs current source; original source-path/HANDOFF/plan preservation. Research payloads not opened by this verifier. |
| `ldd /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/dist/delightfully-backend/delightfully-backend` | No missing dependencies on this host. |
| `git diff --check`; `git diff --cached --name-only`; ref/status and initial hash snapshot checks | Clean whitespace; no staged files; HEAD/branch unchanged; original paths retained; HANDOFF/plan initial hashes unchanged by this writer. |

Incidental inspection failure: `cat ruff.toml` returned not found (no such project
file); actual Ruff configuration/discovery still worked. No runtime/tool launch
failure or CLI fallback occurred. Every failed regression/diagnostic above was
investigated, not reclassified as a pass. No paid/live compatibility call followed.

## Final artifact — consume r9, not superseded r8/r7

- Manifest:
  `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/manifest.json`
- Manifest SHA256: `2afdb73a881908f5f97e0bd21c9b299bcb52f9877b0eed07a7924a4345d0e355`.
- Complete bundle: adjacent `dist/delightfully-backend/`, **240 paths**; `_internal/`
  mandatory. Entry SHA256:
  `19f94bef4d3b35a2144030a3f10bc9c2b11bc6f8b3a55b831046ea766a616a99`.
- All paths/hashes/source bytecode verified; no model, credentials, private audio,
  DB or evaluation datasets bundled. Entire r9 root read-only; no earlier artifact
  mutated. r8 remains available only as superseded diagnostic history.
- Packaged CPU synthetic-only smoke uses existing approved model, no copy/download.
  No usable human speech transcript is claimed. Runtime/tool platform limits remain
  Linux x86-64/Fedora/glibc 2.43; PyInstaller 6.22.3/pywhispercpp 1.5.1 as pinned.

## Four evidence categories / residual gates

1. **Offline implementation:** 194 tests and configured diagnostics pass. All backend
   findings/sub-observations have code/test evidence above. Independent fresh review
   and supervisor acceptance remain required; this writer is not the acceptance gate.
2. **Packaged/audio:** current r9 backend read-only/outside-checkout/headless/real local
   synthetic CPU inference verified. Desktop consumes/stages/packages independently.
   No native GUI/Tauri IPC/window close, physical microphone/human speech, macOS/Metal
   or other-Linux portability proof. Python is absent from tested child PATH, not
   physically uninstalled. Seven upstream desktop notice-file/legal-release gaps
   remain external and are not a backend code fix claim.
3. **Live providers:** zero new calls. Historical exact OR Jev/NONE/hazard evidence,
   six attempts/USD 0.000413734, blocked normal drafts and unreached verifier remain
   historical. Additive citation and retry fixes are offline compatibility evidence,
   not live success or proof of the unknown historical FAIL cause.
4. **Original research:** corpus/prompts/profiles/results/held-out material unchanged;
   no human labels, consent, recordings, split/freeze/grading/evaluation or shared
   milestone integration fabricated. Synthetic single-author fixtures are engineering
   evidence only, not field research or safety certification.

---

# Historical r7 and earlier verification (retained, not current fix acceptance)

# Backend application verification — resumed 2026-10-28 PDT

Scope: saved desktop plan Tasks 3–6 plus backend packaging/setup from Task 8,
after the Tasks 1–2 foundation. Verification began on `uv-fastapi` at
`6895d0d9596c35bed87908fe38277d814f005609`; the user subsequently requested local
POC commits in both repositories. This document is included in the backend commit
whose parent is that checkpoint. Earlier uncommitted/index/HEAD statements record
verification-time state, not an instruction to undo the later commits. Worker
reports describe their own lack of subdelegation; supervisor bounded delegation is
recorded in HANDOFF. No push/deploy/branch switch/history rewrite, milestone
integration, extra model downloads, paid research evaluations, held-out inspection
or workplace/audio upload.

Latest user authorization allowed USD 1 TOTAL synthetic-only application smoke
spending, backend worker only after offline green. **Six HTTP attempts, provider-
reported known USD 0.000413734 total; conservative cumulative reservation USD 0.06.**
Paid calls are stopped after the approved distinct-alias rerun did not pass checks.
Unspent authorization is not permission for desktop/reviewer calls. Local commits
are authorized but remain supervisor-owned after final acceptance.

## User-requested local commits — 2026-10-28 PDT

User explicitly requested the two drafted local commits after bounded acceptance.
Desktop initial `poc` commit: `60108f9ee4b261cab11bf90650183f2c1077544d`.
The backend commit containing this document tracks the source/tests/setup/packaging
and updated single HANDOFF; credentials/models/recordings/databases/builds stay
ignored. No push, deployment, new review, paid call or download accompanies this.

Fresh pre-commit full suite: **169 tests / 20.091 s / OK**, no skips, with
`uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .`.
Desktop `pnpm check`, `pnpm test` (**31 Vitest + 4 staging**), `pnpm test:native`
(**26 Rust**), `pnpm test:host`, and existing-Chromium `pnpm test:e2e` (**4 browser/
mock tests**) all passed again. Full commands and unresolved limits remain below.
Temporary repeat logs: `/tmp/delightfully-poc-commit-20261028/`.

Full staged `git diff --cached --check` reports only copied upstream-license
whitespace: three space-only lines in `packaging/licenses/PyInstaller.txt` and a
final blank line in `GCC-Runtime-Exception-3.1.txt`. These license texts are preserved
verbatim, not silently normalized. The same staged check excluding
`packaging/licenses/*` is clean; staged file/secret-pattern audit excludes actual
credentials, models, recordings, databases, builds and research dataset changes.

## Supervisor final verification / bounded acceptance — 2026-10-28 PDT

The supervisor accepted **offline implementation and Linux headless r7 package
integration only**, after the fresh source-only review and regression-first fix
pass below. No second review or paid loop was launched. Both trees were
unstaged/uncommitted at this verification checkpoint; later user-requested local
commits are recorded above. No push/install/deployment or research integration.

Fresh supervisor commands (worker build/native-inference evidence remains
separately attributed below):

| Command/check | Actual result |
| --- | --- |
| `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` | **169 tests / 19.742 s / OK**, no skips |
| `uv run --locked python -W error::ResourceWarning scripts/verify_packaged_backend.py /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/dist/delightfully-backend/delightfully-backend` | PASS: read-only/unrelated cwd/no Python on PATH, auth/index/NONE, missing setup, pending cancel survives registration with no usage, metadata-only logs, EOF/closed port |
| Desktop `pnpm check`, `pnpm test`, `pnpm test:native`, `pnpm test:host` | PASS: 0 Svelte errors/warnings, **31 Vitest + 4 staging + 26 Rust tests**, real compiled Rust host/lifecycle checks |
| `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/home/ktsg/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome pnpm test:e2e` in desktop | PASS: **4 browser/mock E2Es**, no download; screenshot inspected with explicit DEMO/synthetic/incomplete-cost notices |
| Fresh deb extraction, read-only chmod, `python3 -W error::ResourceWarning ../delightfully-desktop/scripts/verify_native_host.py ../delightfully-desktop/src-tauri/target/debug/examples/backend_probe /tmp/delightfully-poc-resume-20261028/supervisor-final/deb-root/usr/lib/Delightfully\ POC/backend` | PASS: normal stop/reap and parent SIGKILL/backend EOF exit 0; real pending-cancel Ask/transcribe, empty usage, five metadata-only rows, unrelated DB preserved |
| Independent source/staged/extracted r7 and notice rehash, build artifact/input identity | PASS: **240 backend paths + manifest**, **878 notice files**, exact path sets/read-only resources; desktop ELF differs only by exact Tauri UNK→DEB package marker; corpus/prompts/config match checkout |
| Configured `lsp_diagnostics` on eight changed Python files | Ruff 0 diagnostics; Ty 0 errors/warnings, 12 hints (unused interface/test locals/parameters) |
| Source preservation / empty-index assertions / `git diff --check` | All original backend and 51 desktop source paths retained, exactly one new backend test file, intended changes only; both indexes empty |

Supervisor evidence is temporary at
`/tmp/delightfully-poc-resume-20261028/supervisor-final/`; this document and HANDOFF
retain the durable summary. No supervisor native-inference rerun, physical mic,
GUI, macOS, vendor request or human research was performed. Worker-recorded Linux
builds, 169-test RED/GREEN and native synthetic-PCM evidence below were checked
against current source/artifact hashes, not relabelled supervisor-run builds.

The reviewer P1s were independently reproduced before fixes; their regressions and
full suites now pass. The minor provider-centric recovery message for missing
local models is deferred: it is safely failing but can misdirect setup. Strict
whole-job vocabulary can refuse valid paraphrases; generated-detail context checks
remain limited, not general vehicle/component recognition or safety certification.

## Authorized P1 review fix pass — final application r7

Fresh read-only review identified three P1s; the supervisor independently
reproduced them and authorized only these corrections. No extra review loop,
paid call, credential access, model download, desktop edit or HANDOFF edit.

- **Whole-job binding:** broad replacement wording plus the limited context words
  could quote pad steps for an unsupported brake hose or Toyota Corolla. Before
  expanding any whole-job quote, the selected title's component/side terms must
  be positively present, and other content words must belong to that title,
  its vehicle, or a small fixed request vocabulary. Unknown hose/line/cylinder/
  cable/vehicle terms now return NONE, including a valid pad request with an
  extra hose. Valid pad whole-job quotes and ordinary detail behavior remain.
  This conservative fixed-corpus guard can refuse valid paraphrases; it is not
  a general component/vehicle NLP system or a new retrieval experiment.
- **Cancel-before-registration:** previously `/cancel` forgot an ID if `_begin`
  had not yet registered it, allowing all model stages to run after cancellation.
  `RealServices` now retains up to **1024 unmatched cancellation UUIDs** in memory,
  without expiry/eviction. Registration atomically consumes its slot and sets
  that UUID's event before model stages. Accepted cancellation stays idempotent;
  different IDs cannot cancel each other. A completed uncancelled ID, capacity
  exhaustion, or shutdown rejects a new reservation (`false`). Active cancellation
  and previously accepted IDs still return true. Reservations/history are
  process-session-only; cancel alone creates no operation log row. Fields stay
  protocol v1, but unknown-ID acknowledgement **changed from false to accepted
  true** within these limits; `poc-contract.md` specifies the exact semantics.
- **Spelled teen quantities:** thirteen through nineteen were absent from
  `SPELLED` and bypassed both spelled and digit checks. All seven now block as
  `spelled_number` before verification; valid digit/citation checking is retained.

Evidence directory for this pass:
`/tmp/delightfully-poc-resume-20261028/backend/worker-p1-fix/` (temporary only).

| Command/check | Actual result |
| --- | --- |
| New whole-job tests before fix | RED: 2 tests / 8 subtest failures; unknown/insufficient bindings returned QUOTED. GREEN with all pipeline tests: 17 tests / 0.147 s. |
| New teen table/check and pipeline tests before fix | RED: 2 tests / 14 subtest failures; all seven bypassed checks and reached PASS. GREEN checks/pipeline: 27 tests / 0.162 s. |
| New Ask/transcribe pre-`_begin` barrier and capacity tests before fix | RED: 3 failures, early cancellation acknowledged false. GREEN services/operations: 11 tests / 0.245 s; both barriers now invoke zero fake model stages/native load or inference, one log record, no success. |
| `uv run --locked python -W error::ResourceWarning -m unittest tests.test_pipeline tests.test_checks tests.test_services tests.test_operations tests.test_pipeline_native_citations tests.test_server tests.test_transcribe tests.test_sidecar` | **69 tests / 6.375 s / OK**, no skips; ordinary busy lease, cancellation isolation, deadlines and known usage remain covered. |
| `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` | Final **169 tests / 18.906 s / OK**, no skips; earlier full run 19.309 s. Seven added tests versus r6's 162. |
| Ruff/Ty CLI + formatting on `app/checks.py app/pipeline.py app/services.py tests/test_checks.py tests/test_pipeline.py tests/test_services.py scripts/verify_packaged_backend.py` | Passed. Initial request-vocabulary literal, loop closure and nested-with lint diagnostics corrected. |
| `uv run --locked python -W error::ResourceWarning /tmp/delightfully-poc-resume-20261028/backend/worker-p1-fix/check_lsp.py` | Actual Ruff/Ty LSP: 7 changed files each, zero errors/warnings; Ty 12 severity-4 unused-parameter hints, exit 0. |
| Unique r7 build, all-path rehash and default/optional native packaged smokes | Passed; 240 paths, corpus/prompts/config unchanged from r6; r5/r6 untouched. Updated smoke proves accepted early cancellation survives registration with ERROR/cancelled/no usage, and completed uncancelled UUID remains false. |
| `git diff --check`; empty index; source-hash preservation | Passed. Only three runtime modules, three test files, smoke script, contract and three current POC docs changed; all other pre-existing work and HANDOFF preserved. |

Historical live draft cause remains **unknown**. This P1 fix pass and the earlier
native-segmentation correction do not establish live generated/verifier success.
Historical spend remains USD 0.000413734, six calls, USD 0.06 reservation; zero
new calls. Final r7 desktop reconciliation and supervisor bounded acceptance are
recorded above; this section retains the backend worker's fix-pass evidence.

## Earlier bounded resume: offline native-citation diagnosis

The user explicitly resumed the paused checkpoint; this is a continuation, not a
foundation rebuild. Backend-only edits; `docs/HANDOFF.md` remains supervisor-owned.
All pre-existing tracked/untracked files were preserved; nothing staged/committed.
**Zero new paid calls**: cumulative historical spend/reservation above is unchanged.

**Demonstrated offline bug, not the unknown historical live cause:** native Messages
can place uncited whitespace or terminal punctuation in separate text blocks after
cited text. Previously `check_answer` rejected a whitespace block as
`invalid_content` and punctuation as `uncited_claim`, so valid fixtures exhausted
both drafts without reaching verification. The verifier also split claims at native
block boundaries rather than complete answer sentences. Provider transport already
preserves native content/ranges correctly; both generation document data and
`Source.text` already use the same vehicle/title/section/body formatter. No provider
identity, citation-range/text rule, prompt, config, threshold or corpus was changed.
Raw historical drafts/reasons are lost; these regressions **do not establish why
the earlier live drafts failed or turn the historical live FAIL into PASS**.

`checks.answer_claims` now assembles complete sentences while preserving the exact
answer text and each native citation. Only whitespace and `.?!`-only blocks may
omit citations; words/numbers still require their own valid citations. Numbers and
units are checked as complete quantities across block boundaries, against every
contributing block's **own** evidence, preserving within-block order: an adjacent
block cannot lend a number. Jev validates each complete claim against its associated
source spans, plus responsiveness; exact models and >=0.9 thresholds remain intact.
Only per-attempt blocker codes, attempt number and native block count were added to
metadata (`draft_checks`); no draft/question/answer/key/audio is logged.

Fresh evidence is in the worker-specific temporary directory
`/tmp/delightfully-poc-resume-20261028/backend/worker-diagnosis/` (not durable authority):

| Fresh command/check | Actual result |
| --- | --- |
| `uv run --locked python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline_native_citations` before runtime fixes | RED: 5 failures / 7 subtest errors; valid segmented drafts returned FAIL, verifier not reached, per-attempt metadata absent. Corrected an initial test citation-length typo before the authoritative RED. |
| `uv run --locked python -W error::ResourceWarning -m unittest tests.test_checks.AnswerChecksTests.test_quantity_cannot_borrow_citation_from_another_native_claim_fragment` during implementation | RED: exposed overly broad evidence union; corrected before packaging, preserving per-block numeric isolation. |
| `uv run --locked python -W error::ResourceWarning -m unittest tests.test_checks tests.test_pipeline_native_citations tests.test_pipeline` | GREEN: **30 tests, 4.169 s**, no skips. Production Jev/Claude HTTP clients use explicit loopback fixtures, real FTS/pipeline/logs; direct and exact OpenRouter profiles reach PASS/RERUN_PASS offline. |
| `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` | **162 tests, 18.290 s, OK**, no skips; earlier fresh run 162 / 18.400 s. 11 new tests versus the 151-test application checkpoint. |
| `ruff check app/checks.py app/pipeline.py tests/test_checks.py tests/test_pipeline_native_citations.py` | Passed. |
| `ty check app/checks.py app/pipeline.py tests/test_checks.py tests/test_pipeline_native_citations.py --python .venv/bin/python` | Passed. Initial fixture method-reassignment type errors were corrected without changing production behavior. |
| `uv run --locked python -W error::ResourceWarning /tmp/delightfully-poc-resume-20261028/backend/worker-diagnosis/check_lsp.py` | Actual Ruff/Ty LSP initialize/open/pull-diagnostic/shutdown: four changed files each, zero diagnostics, both exit 0. Harness initially requested diagnostics before didOpen settled; server cancellation was corrected by waiting for document processing. |
| Git-visible application/test/script source compilation; prompt/config JSON parse | **38 Python sources / 3 JSON files** valid; no interrupted/truncated write found. |
| Existing packaged smoke script against immutable r5 | Passed fresh, read-only/outside checkout/no Python on PATH/empty credentials; no r5 mutation. |
| r6 build, all-path rehash, default and optional synthetic-native packaged smokes | Passed; exact artifact/commands below. |
| `git diff --check`; `git diff --cached --name-only` | Passed; index empty. Worker source snapshots confirm HANDOFF, corpus, prompts and all unrelated pre-existing files unchanged. |

Planted wrong numbers/units, spelled numbers, wrong document/index/text/ranges,
uncited substantive text and a third sentence still block. Support/responsiveness
below threshold, invalid exact verifier model and explicit vehicle mismatch still
fail closed. Per-attempt metadata retains only safe codes/counts, regression-checked
against raw fixture question/draft/credential markers. These synthetic tests are not
research accuracy measurements or a live-provider compatibility test.

## Implemented / contract

`app/schemas.py` is unchanged from the protocol-v1 freeze. `poc-contract.md`
updates implementation/status explanations, not wire fields. Real services now
wire explicit providers, FTS top 12, exact validated pick, context guards, verbatim
hazard/job quoting, two-sentence generation, strict citations/quantities, Jev
support/responsiveness, one regeneration, serial cancellation/deadlines and lazy
CPU base.en PCM WAV voice. No runtime fake provider/fallback. Missing setup remains
usable; no-candidate NONE calls no vendor; quotes do not require a generation key.
Late configuration failure after a billed pick remains an ERROR result with usage;
pre-vendor configuration failure is a 503 envelope. Unknown cost is never zero.

App-owned index rebuild is atomic and separate from request logs/unrelated DBs.
One metadata-only row per valid operation UUID, including busy/shutdown rejection;
replay IDs do not overwrite their original record. No question, answer, filename,
credentials or audio is persisted. Known metadata survives failure/cancellation.
Late blocking workers retain the busy lease until done; EOF cancels and has a
three-second process-exit watchdog. Cancellation cannot refund/undo a vendor call.
Auth precedes bounded streamed receipt; multipart stays in memory and closes even
incomplete parts. Docs/debug/CORS/proxy headers/access logs and native FastAPI
telemetry/automatic exporters are disabled. Provider redirects/proxies are disabled.

## Historical 2026-10-27 offline checkpoint

The following table records the previous application stage, not the latest resume
counts (see above). Commands ran in this checkout unless stated otherwise:

| Command | Actual result |
| --- | --- |
| `uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .` before application edits | 107 tests, 5.369 s, OK; foundation baseline |
| Same full command, final | **151 tests, 14.374 s, OK, no skips** (original 79 + foundation 28 + application 44) |
| `uv run --locked python -W error::ResourceWarning -m unittest tests.test_provider_profiles tests.test_jev tests.test_claude tests.test_config tests.test_first_signal tests.test_checks tests.test_pipeline tests.test_transcribe tests.test_services tests.test_operations tests.test_server tests.test_sidecar` | **112 tests, 14.389 s, OK, no skips** |
| `ruff check` on changed application/scripts/tests; `ty check` on changed production modules and `scripts/ --python .venv/bin/python` | Passed, Ruff 0.17.3 / Ty 0.0.92 |
| `python3 /tmp/delightfully-poc-supervisor/backend-application/lsp_check.py` | Actual Ruff/Ty LSP initialize/didOpen/diagnostic/shutdown on **25 changed Python files** each: no errors/warnings; Ruff 0 diagnostics, Ty 29 severity-4 unused-parameter hints in interface/test methods |
| `git diff --check`; `git diff --cached --name-only` | Passed; no staged files |
| Manifest rehash / known-key scan | Every final manifest path checked; no `.env`, models, eval/test datasets, audio or known key values in Git-visible source or bundled resources |

TDD REDs preceded implementation for missing provider/pipeline/voice/services
behavior and consequential cases: exact alias selection, invalid distributions,
redirect credential forwarding, malformed Jev reply being retried into success,
whole-job expansion of a detail question, missing failed-stage cost, busy-log
cardinality, native non-speech markers, stale per-draft responsiveness, late config
failure dropping known usage, inherited telemetry, and worker queue-error handling.
Fake only model HTTP/native audio boundaries; real FTS, orchestration, logs,
serialization, concurrency and subprocess lifecycle are exercised.

All new lint/type issues were fixed. An initial full-directory Ty invocation also
reported the pre-existing heterogeneous-builder inference issue in unchanged
`app/db.py`; authoritative runtime tests and changed-file diagnostics pass. One
secret-scan command used system Python without project Pydantic; corrected to the
locked interpreter and passed (not counted as a behavioral RED). A shared temporary
LSP harness was overwritten by the desktop lane; preserved it and reran under the
unique backend path above. Do not use the unrelated three-desktop-file LSP JSON.

## Final Linux onedir (use application r7; r5/r6 and earlier remain immutable)

```bash
uv sync --locked --python /home/ktsg/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13 --group build
uv run --locked --group build python scripts/package_backend.py \
  --output /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7
chmod -R a-w /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7
uv run --locked python -W error::ResourceWarning scripts/verify_packaged_backend.py \
  /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/dist/delightfully-backend/delightfully-backend
# Optional real native adapter proof, synthetic non-speech only; no vendor calls:
uv run --locked python -W error::ResourceWarning scripts/verify_packaged_backend.py \
  /home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/dist/delightfully-backend/delightfully-backend \
  --model-path /home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin
```

- **Whole bundle:** `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r7/dist/delightfully-backend/`.
  **Manifest:** adjacent build-root `manifest.json` (two directories above bundle).
- **240 file paths**, approximately **94 MiB**. Executable SHA256:
  `4ef15d4e6b892d1db9d70056846782f26716a99bdf87e770151b2043c0759eb4`.
  Manifest SHA256: `9a5389b22f55bc25669c4ceb20283b24810bbf433f4dbd573a2f176481b5e0aa`.
  All 240 paths rehashed; corpus/prompts/config bytes match r6. Approximately
  94 MiB on disk (128,156,420 bytes summed over manifest paths, including linked
  library aliases). Entire r7 build root is read-only.
  Copy executable **and complete `_internal/` layout**; never overwrite a running
  host's bundle. Earlier immutable artifacts are superseded, not modified.
- Linux x86-64 / Fedora kernel 7.2.13-200.fc44 / glibc 2.43 only. uv CPython **3.13.15**,
  PyInstaller **6.22.3**, SQLite **3.53.1** FTS5, OpenSSL **3.5.7**, zlib **1.3.2**.
  Dependencies pinned in `uv.lock`; wheel/native/library/resource paths and hashes
  in manifest. No global install/cmake needed. Models/builds stay outside Git.
- Both final smokes passed: read-only install, unrelated temp cwd with trap dotenv,
  no PYTHONPATH, `PATH=/nonexistent`, `PYTHONHOME=/nonexistent`, external writable
  app-data, exact ready-only stdout, auth/401, real index, zero-call NONE, missing
  keys/model errors, cancel idempotence, EOF exit 0/closed socket, separate
  metadata-only DB and unrelated DB preservation. This removes Python from PATH,
  not physical system uninstallation. `ldd` reports no missing native dependency.
- Native optional run loaded approved model through **real packaged API/adapter**:
  cold/warm synthetic DC PCM produced no-speech-marker rejections (422, no usable
  transcript), **1202.8/872.4 ms** (fresh r7). Voice remained usable; typing
  unaffected. This is not human speech or accuracy evidence. Earlier r1 exposed the marker as text;
  regression now blocks it. No additional model, recording or vendor audio calls.
- Expanded runtime/transitive metadata and principal native license texts are
  bundled (`packaging/THIRD_PARTY_NOTICES.md`, `packaging/licenses`). This is an
  unsigned local proof, not exhaustive standalone-CPython legal/release clearance.

Approved base.en remains outside bundle/Git at the path above: **147,964,211 bytes**,
upstream revision `5359861c739e955e79d9a303bcbc70fb988958b1`, upstream/actual SHA256
`a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002`.
Source: `https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.en.bin`.
Hash is rechecked before lazy construction; no alias/implicit model downloads.
Binding **pywhispercpp 1.5.1**, whisper.cpp 1.8.5 / ggml 0.13.1. Foundation's real
source/frozen float32-silence/abort proof remains valid: callback invoked once,
zero aborted segments; source/packaged abort **859.4/866.1 ms**, not instantaneous.

## Historical 2026-10-27 profiles / bounded live results

No profile/catalog lookup or vendor call was repeated during the offline-only
resume. The earlier checkpoint recorded these free sources as rechecked: OpenRouter `guides/community/typesafe-sdk.md`, `jev.md`,
`api/api-reference/systemone/submit-a-system-one-request.md`,
`api/api-reference/anthropic-messages/create-a-message.md`; public `/api/v1/models`
and per-model `/endpoints`; Anthropic `about-claude/models/overview.md` and
`build-with-claude/citations.md`. The old Messages URL returned 404; used the
current official `create-a-message` route. General model catalog omits Jev 1.13,
but its per-model endpoint metadata and official guide establish availability,
exact served identity and USD 0.000000042/input-token pricing.

| Stage/provider | Requested | Exact expected served |
| --- | --- | --- |
| Jev/direct | `jev-1.13.0` | `jev-1.13.0` |
| Jev/OpenRouter | `typesafe/jev-1.13` | `typesafe/jev-1.13-20260917` |
| Claude/direct | `claude-haiku-5-5` | `claude-haiku-5-5` |
| Claude/OpenRouter | `anthropic/claude-haiku-5.5` | `anthropic/claude-haiku-5.5` |

Direct pins preserved; mixed selection tested offline. OpenRouter Haiku is a
**distinct mutable alias configuration**, approved by supervisor after dated
identity rejection, not the dated snapshot or automatic fallback. The initial
requested/expected `anthropic/claude-haiku-5.5-20261007` returned the alias and
correctly failed exact validation. Never strip namespaces/dates or set expectation
from the reply. Native document/citation/refusal/truncation transport is tested
with fake HTTP; live generated citation/verification parity remains unverified.

| Predeclared synthetic case | Outcome | HTTP calls / known USD |
| --- | --- | --- |
| Normal rear bracket torque, initial dated profile | ERROR, mismatched Claude identity rejected; no generated text delivered | 2 / 0.000153892 |
| Off-topic `weather zeppelin tomorrow` | NONE, no candidates | 0 / 0 |
| Fictional rear-brake rolling hazard | QUOTED, exact `rear-brake-pads#8` with one code-built citation, no generation | 1 / 0.000064050 |
| ONE separately configured alias normal rerun | FAIL: two drafts blocked by deterministic checks, verbatim `rear-brake-pads#6`/one code-built citation, unconfirmed; verifier **not reached** | 3 / 0.000195792 |

**Total provider-reported USD 0.000413734, six requests; reserve USD 0.06 < cap USD 1.**
Normal cases are not live PASS. Do not infer that generated citation semantics
worked from code-built quote citations. No further paid calls, model substitution,
cancellation smoke or research eval. Temporary smoke metadata DBs were disposable;
summary retained verdicts/IDs/usage, not raw drafts or individual blocker reasons.
That limits root-cause attribution; it is not evidence of which exact checker failed.

The earlier checkpoint recorded full evidence/logs/LSP/ledger under
`/tmp/delightfully-poc-supervisor/backend-application/`; that temporary directory
is absent on resume. The historical `live_smoke.py` / `live_smoke_alias.py` references
are **not permission to recreate/rerun paid calls**. Fresh offline evidence is in
the worker-specific resume directory listed above.
After smoke spending stopped, a regression caught vehicle metadata omitted from
generation/verification evidence. Both now reuse the vehicle-aware source formatter;
config records `source_context=vehicle-title-section-body-v1`. No additional paid
call was made, and this is not claimed to explain/fix the earlier draft blockers.
Unchanged config SHA256: `1b68a88d867a643040381c03de035911d9eddff5a72242e26ff1f641dba73f78`.

## Four categories / remaining gates

1. **Offline implementation:** 169 backend tests passed, native packaging/lifecycle
   and conservative failure paths verified. Context/quantity/sentence parsing is
   intentionally limited; same-family model checks/sources do not certify safety.
2. **Desktop/audio:** complete r7 is staged and packaged in the Linux deb; supervisor
   reran actual Rust-host/read-only extracted-resource integration. Backend local
   native API evidence is synthetic only. This is not GUI/microphone proof.
   DISPLAY/WAYLAND_DISPLAY empty;
   capture/control nodes exist but are inaccessible to this user. No human audio,
   macOS/Metal or cross-Linux portability evidence.
3. **Live providers:** exact OR Jev, NONE and hazard quote verified; normal
   generated PASS/verifier and direct/mixed live parity **not** verified. Dummy
   keys are not fake mode; desktop/reviewer must not POST to vendors in native tests.
4. **Original research:** no closure fabricated. Preserve the consolidated HANDOFF
   human labels/split/freeze/anchor/recording/grading/paid-scoring gates. No shared
   milestone integration or held-out tuning.

Fresh read-only review identified the three P1s corrected in the authorized pass;
no additional review loop was launched. Desktop r7 reconciliation and supervisor
bounded offline/headless acceptance are complete (evidence above). Both repositories'
local POC commits were subsequently requested by the user (recorded above).
GUI/audio/live-provider/research/release gates remain open.
