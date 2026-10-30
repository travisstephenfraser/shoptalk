# Delightfully.ai — r9 fixes verified; final independent review outstanding

_Last updated: 2026-10-29 PDT, for the user-requested local fix commits after fresh verification._

## Current state — start here

The actionable findings from both Opus HIGH adversarial reports are implemented,
with regression/evidence matrices in both repositories' `docs/verification.md`.
Supervisor verification passes, including the complete r9 backend and rebuilt
Linux desktop package. The user subsequently requested **“make commits”** using
the two drafted messages; this handoff is included in the local backend fix commit.
**Final independent review is still outstanding; a local commit is not independent
acceptance, and self-review/tests do not close that gate.**

- Backend: `/home/ktsg/school/cs160/final-project/cs160-delightfully-ai`, branch
  `uv-fastapi`. The fix commit containing this handoff has parent
  `fb8808a5c2580b05eebc2854970131fdd7146c18`; use `git log -1` / `git rev-parse HEAD`
  for its exact ID. Title: `fix: harden answer validation and request finalization`.
- Desktop: sibling `/home/ktsg/school/cs160/final-project/delightfully-desktop`,
  `poc`, fix commit **`f7aa167bf95bc733b49cedb931280c385f2d528a`**
  (`fix: address native permission, cost, and lifecycle gaps`), parent
  `60108f9ee4b261cab11bf90650183f2c1077544d`. Original commits remain in history.
- Backend fix source/tests/docs and saved plan are tracked by the requested commit.
  Desktop fix commit includes 16 modified + 2 new files (`permissions.rs` and
  `write-build-manifest.test.mjs`). All original source paths are preserved;
  generated artifacts, credentials, models, recordings and databases stay ignored.
  Earlier uncommitted/index-empty statements are pre-commit checkpoint history.
- No branch switch/reset/clean/stash/amend/history rewrite, push, package install/
  deployment, credentials access or research integration. The user explicitly
  authorized the local staging/commits; no worker owns either repository.
- Read `../AGENTS.md`, `CLAUDE.md`, current READMEs/verification files,
  [protocol contract](poc-contract.md), and
  [fix plan](superpowers/plans/2026-10-28-opus-adversarial-fixes.md).
  Historical [desktop POC plan](superpowers/plans/2026-10-27-disposable-desktop-poc.md)
  and [execution prompt](superpowers/plans/2026-10-27-disposable-desktop-poc-execution-prompt.md)
  retain design context; this current checkpoint overrides stale pause/commit/
  artifact assertions. Do not restart old automatic workflows or foundation work.

## Permission and review history

The user requested “fix all findings”, paused after writing the fix plan, then
explicitly resumed. Bounded workflow `9a5d5e67-a084-4615-b2e0-72189a8a12e6` ran
one backend and one desktop writer, then desktop artifact reconciliation. No
child delegation; writers never edited each other's repository or this handoff.

The final Opus HIGH review failed **HTTP 402** before a review was produced:
65,536 output-token reservation versus 63,828 remaining review-provider allowance.
No billing/key settings were changed. The user then explicitly selected **“Approve
a different reviewer”** (GPT-6.1-sol) and **“finish the task”**. The resumed tool
set no longer exposes native subagent delegation, so that approved alternate
could not be launched. No alternate CLI/SDK/provider workaround or fake review
was used. **There is no post-fix independent-review report or Opus acceptance.**
Supervisor source inspection/self-review and test execution are recorded as such.

Original Opus reviews: retained session output directory
`/home/ktsg/.pi/agent/sessions/--home-ktsg-school-cs160-final-project-cs160-delightfully-ai--/subagent-artifacts/outputs/7f650531-a454-4f14-a148-edba36f77cec/`,
files `opus-high-backend-adversarial-review.md` and
`opus-high-desktop-adversarial-review.md`. Implementation reports are under the
same output parent, directory `9a5d5e67-a084-4615-b2e0-72189a8a12e6/`:
`backend-opus-fixes.md`, `desktop-opus-fixes.md`, `desktop-opus-final-integration.md`.
Repository verification documents retain the durable ID→test/disposition summary.
Do not rely on `/tmp` helpers surviving; several old worker helpers were absent
on the final session and all necessary checks were reconstructed/rerun.

### Spending and safety boundaries remain unchanged

- **ZERO new application/vendor/eval calls.** Historical application smoke totals:
  **USD 0.000413734 actual / six attempts / USD 0.06 conservative reservation**,
  against historical USD 1 total authorization. Paid calls remain stopped; unused
  budget is not renewed permission. Review-provider quota is separate from these
  application totals. Never read/print `.env`, credentials or account-management URLs.
- No model/browser downloads, global/privileged installs, real worker material,
  held-out tuning, shared milestone integration or fabricated human/release checks.
  The already-approved base.en may be used only for local synthetic tests.
- Preserve exact direct Jev `jev-1.13.0`, OpenRouter request `typesafe/jev-1.13` /
  expected `typesafe/jev-1.13-20260917`, direct Claude pin, and the separately
  approved mutable Haiku OR alias `anthropic/claude-haiku-5.5`. No ID normalization,
  fallback, model substitution or relaxed validation. All demo corpus values are
  invented; sources/checks are not maintenance guidance or safety certification.

## Findings closed by code/tests/documentation

Complete test names and RED→GREEN commands are in both verification files.

- **Backend B-P1-1, B-P2-4:** exact whole numeric/code token matching, not decimal/
  identifier fragments; block unsupported Unicode/fraction/spelled/multiplier/
  ordinal forms. Native block evidence remains isolated; clean exact controls pass.
- **B-P2-1:** allowlist only validated citation wire fields, retaining all required
  range/text/title/index checks while ignoring additive provider metadata.
- **B-P2-2, B-P3-2:** distinguish per-attempt ceiling from total deadline; exactly
  one temporary retry within total budget, no retry on cancellation/invalid replies;
  every actual attempt retains known-or-null usage, including failure paths.
- **B-P2-3, B-P3-3:** ambiguity before procedural hazard quotation; generic vehicle
  words/determiners/shop-wide context no longer cause false foreign mismatches;
  explicit wrong side/vehicle and positive whole-job binding remain guarded.
- **B-P3-1:** shared cancellation/result/log finalization; accepted cancellation
  cannot return/log PASS, new post-final cancel returns false. Preserve one row,
  replay isolation, late-worker busy lease, transcription deadline/cancellation.
- **B-P3-4, B-P3-5:** newline/list/semicolon claims count toward the limit; valid
  generated NONE returns NONE; sanitized authenticated 404/405 envelopes; explicit
  missing/unreadable dotenv now fails safely (`None` remains optional/no cwd search);
  versioned owned-index identity rebuilds only the index, not logs/unrelated DBs.
- **Desktop D-P1-1:** actual builder registers microphone-only trusted-local-main
  policy, denying other permissions/origins/windows. Linux Record is explicit
  in-app consent, not a promised OS dialog or proof recording works on hardware.
- **D-P2-1:** empty HTTP-200 usage is known zero, guaranteed pre-work errors do not
  contaminate totals; distinguish pre-submit cancellation from stale/transport
  failures, which remain unknown when billing cannot be determined.
- **D-P3-1 through D-P3-5:** settled/false-cancel feedback, stale-content/known-usage
  preservation, correct backend/model/no-speech recovery, and truthful limited
  zeroization wording. Previous deferred missing-model recovery text is fixed.
- **Desktop test/residual observations:** transient health retry; nonblocking exit
  cleanup; local never-submitted cancellation avoids unused backend reservations;
  correctly named readiness-timeout test; scripts/tests/examples included in public
  build identity; real Rust-host model-present ready-only-stdout proof.
- **Additional supervisor correction:** the new exit callback originally prevented
  the follow-up ExitRequested raised by its own `app.exit(0)`. The new real exit
  decision regression failed first (WaitForCleanup instead of Allow). Atomic cleanup
  completion now allows follow-up exit while duplicates wait during cleanup. Full
  tests/Clippy, final desktop rebuild and extracted checks pass. Actual GUI close
  remains external; this is policy/source/build evidence, not a window test.

Documented rulings: the bounded 2-second UI status-poll lag is fail-closed UX delay,
not a demonstrated content/orphan/cost bug. Dev/install data sharing is explicitly
warned about, not a new product-layout requirement. Manifest integrity is relative
to the selected local manifest, not signature/authorship trust. The old bootstrap
test exercised readiness timeout, not writer backpressure; the claim was corrected,
not fabricated. GIL starvation was cleared by the original reviewer experiment,
not a defect fixed here. Transport failure after submission commitment can leave a
session-bounded cancellation reservation; the no-expiry/1024-UUID contract remains.
Finite numeric/context grammar can refuse valid paraphrases and is not universal
semantic recognition. No original actionable code finding is silently deferred.

## Current artifacts — r9 backend plus final rebuilt desktop

| Item | Identity |
| --- | --- |
| Backend manifest | `/home/ktsg/.local/share/delightfully-poc/artifacts/backend-application-linux-x86_64-r9/manifest.json` |
| Manifest SHA256 | `2afdb73a881908f5f97e0bd21c9b299bcb52f9877b0eed07a7924a4345d0e355` |
| Backend executable SHA256 | `19f94bef4d3b35a2144030a3f10bc9c2b11bc6f8b3a55b831046ea766a616a99` |
| Whole backend onedir | Adjacent `dist/delightfully-backend/`; **240 files**, executable + complete `_internal/` mandatory |
| Desktop executable | `../delightfully-desktop/src-tauri/target/release/delightfully-desktop`, **13,628,544 bytes**, SHA256 `236bc6ab29c5a49a9fb5e32c8de814d3be42931ff44f5ebd82c5fa077a622126` |
| Desktop deb | `../delightfully-desktop/src-tauri/target/release/bundle/deb/Delightfully POC_0.1.0_amd64.deb`, **52,127,904 bytes**, SHA256 `afc31560b28955e037312ca6071d51d735c4c0ce05769ad5c95f49a7a787e76f` |
| Desktop build manifest | `../delightfully-desktop/src-tauri/target/release/build-manifest.json`, SHA256 `e062e7b98b16bd6d2ccfd1bf7aa13d293549d282f5ffc0f6f9a3c22f9bdb65e7` |

R8 was built then superseded after a further numeric-code regression; r7/r8/r9
backend roots remain immutable. Final desktop was rebuilt again after the exit
correction; old worker desktop hashes are historical, not current. All 240 backend
paths + manifest, 878 notices and 50 public build inputs match current source/
staged/extracted resources. All 16 app modules + __main__ packaged code objects
match current source. Exact desktop ELF difference is only Tauri's UNK→DEB marker.
No model, credential, recording, database or evaluation/test dataset is bundled.

Existing approved model:
`/home/ktsg/.local/share/delightfully-poc/models/ggml-base.en.bin`,
SHA256 `a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002`,
147,964,211 bytes, upstream revision `5359861c739e955e79d9a303bcbc70fb988958b1`.
Used in place for synthetic tests; no copy/download/provisioning. Desktop's normal
fixed model path/manual provisioning instructions remain in its README.

## Four evidence categories / supervisor fresh commands

1. **Offline:** `uv run --locked python -W error::ResourceWarning -m unittest
   discover -s tests -t .` → **194 tests / 21.871 s / OK**, no skips. Desktop
   `pnpm check`, `pnpm test`, `pnpm test:native`, desktop-feature `cargo test --lib`
   → **54 Vitest + 5 script tests, 35 unique Rust tests** (31 default + 4 feature-only),
   0 Svelte errors/warnings. Existing-Chromium `pnpm test:e2e` → **4 browser/mock
   E2Es**. Configured Ruff/Ty LSP on 16 changed Python files: 0 errors/warnings,
   Ty 21 hints. Rust fmt/Clippy passed. Rust LSP could not start: active toolchain
   lacks rust-analyzer and mise fallback recurses. Install the proper component or
   update its command in `pi-lsp.json`; no toolchain/config change was made here,
   and CLI checks are not relabelled LSP evidence. Screenshot inspected with explicit DEMO,
   synthetic warnings, transcript review/separate Ask and incomplete fixture cost.
2. **Packaged/audio:** supervisor ran backend read-only packaged smoke, then final
   `CARGO_NET_OFFLINE=true pnpm tauri build -- --locked`, `pnpm manifest:build`,
   fresh deb extraction/read-only chmod and `scripts/verify_native_host.py` with
   compiled Rust `backend_probe`, both no-model and explicit existing model. PASS:
   unrelated cwd, no Python on native PATH, empty keys/trap settings ignored,
   index/NONE/errors/cancel, five/seven metadata-only rows, unrelated DB preserved,
   normal stop/reap and parent SIGKILL/backend EOF 0, ready-only stdout. Synthetic
   cold/warm/silence were rejected as no speech, not successful human transcription.
   Final normal-stop timings **1343.9/1023.5/99.3 ms**; parent-SIGKILL mode
   **1240.7/1032.3/100.3 ms**. Integrity/source-bytecode proofs passed before/after.
   No GUI/Tauri IPC/mic/human-speech/macOS/Metal/other-Linux evidence. Earlier actual
   GTK init failures remain failures; no new GUI attempt or install.
3. **Live models:** unchanged historical exact OR Jev/NONE/hazard evidence only.
   Normal live generation ended FAIL/unconfirmed and never reached verifier; raw
   drafts/reasons were lost, cause remains unknown. No offline fix is a live fix
   claim. Zero new application/eval calls; paid calls stopped.
4. **Research:** corpus/prompts/profiles/questions/results/locks unchanged; no human
   consent/labels/recordings/split/freeze/grading or branch integration fabricated.
   Synthetic single-author engineering tests are not user research or safety proof.

Fresh pre-commit repeats passed: backend **194 tests / 21.141 s / OK**, no skips;
all desktop check/54 Vitest/5 script/35 unique Rust/real-host/4 browser suites passed
again. No production code changed after those runs. Pre-commit logs are temporary
under `/tmp/delightfully-opus-commit-20261029/`.

Fresh final evidence is temporary under `/tmp/delightfully-opus-final-20261029/`,
with final extraction/proofs under `rebuilt/`; older `/tmp` files may be gone.
Durable commands, exact identities and finding dispositions are in this handoff
and both verification documents. Dependency/build/artifact files stay ignored.

## Remaining actions / safe next pickup

- Run only the remaining fresh independent review when native delegation becomes
  available. User explicitly approved GPT-6.1-sol after the Opus quota error; do
  not silently change CLIs/keys/quotas or rerun completed workers. Check final code
  and the additional exit regression, not obsolete r7/worker desktop hashes.
- Verify GUI/IPC/microphone/consented speech/window close on an accessible host;
  macOS/Metal/portability require real targets. Typed setup and normalized upload
  remain fallbacks, not claims of a passed physical voice path.
- Keep application paid calls stopped. Any future live diagnosis needs explicit
  direction within recorded cumulative gates, exact profiles and privacy-safe logs.
- Resolve seven documented upstream notice-file gaps/legal audit before release;
  this unsigned, uninstalled local build is not redistribution clearance.
- Complete original human research steps below through the required protocol.
- The user separately requested the two local fix commits after “finish the task”.
  Preserve those commits and any later edits; no push or further automatic commits
  are authorized. Final independent review remains open after these local commits.

Routine checks from this backend directory:

```bash
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
cd ../delightfully-desktop
pnpm check && pnpm test && pnpm test:native && pnpm test:host
cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --features desktop --lib
# Only on a GUI-equipped host; not verified here:
pnpm tauri dev
```

Do not overwrite r9. A future backend rebuild needs a new outside-checkout revision
and complete integrity staging/reverification. Never run paid `evals.first_signal`
as setup. Original stopped automatic workflow stays stopped.

## Historical research block (verbatim retained from pre-existing local handoff)

## Original milestone-2 research work: historical recorded state

The previous handoff, dated 2026-10-16, recorded milestone 2 on the separate `milestone-2` branch:

- 131 passages in 16 documents: 15 synthetic documents plus a real OSHA bulletin with pinned source provenance.
- A 175-question pool, including 25 milestone-1 rows, with 79 new questions written blind by a local model.
- Paraphrase checks and a salted split/lock implementation; the split had not been locked.
- `evals/m2_check.py`, a free keyword/status/sample check, and 8 source-anchor questions.
- Human label checks, the split word/lock, source-anchor review, and 10 recordings remained outstanding.
- Historical tests: 160 tests with one skip on milestone-2, and 79 tests on main. **Not rerun in this session.**

The current local remote-tracking tree has been inspected by filename, not by reading held-out questions. Do not assume human steps are still incomplete without checking the actual artifacts on an authorized pickup; do not assume they have been completed either.

### Historical findings, not current results

The recorded keyword-only check on the pre-split pool, with vehicle words removed, found the correct passage in the top 12 for 116/140 answerable rows, including 43/63 paraphrases. Milestone 1 recorded 20/20 top-12 recall on its smaller set and Jev picking correctly on 19/20 answerable rows. These are synthetic/small, corpus-author-labeled engineering results with substantial authorship limitations, not real-world safety or user evidence. Preserve the original result files and denominators; do not reuse the numbers as newly verified claims.

## Consolidated research-closure checklist

These steps remain separate from application implementation. Any teammate with access may take an appropriate human step after coordinating ownership; do not make all coding wait for Travis or fabricate his participation.

1. **Coordinate the shared branch and team input.** Claim a step in the group chat before editing shared research artifacts. Confirm the team's remaining questions and the deadline for teammate-authored questions. The user's instruction to continue this POC does not settle the team's real user group or research direction.
2. **Teammate questions, if collected.** Writers see only allowed titles/headings; someone else labels against the corpus. Preserve writer labels/quotas and do not rewrite blind text to make it pass. Must precede the lock.
3. **Human label sample.** On the appropriate coordinated research branch, run `python -m evals.m2_check --sample <human word>` once. Record the 20 verdicts as originally given, with attribution, before fixing labels. Rerolling for a convenient sample defeats the check.
4. **Lock once.** Only after the prerequisites and required recorded review, use the second human-supplied word with `python -m evals.split <word>`. Do not generate a substitute word or relock because the result is inconvenient.
5. **Human source-anchor review.** Check all 8 anchor answers against the actual OSHA PDF, with name/date; failed rows must be corrected/dropped and checked again. Preserve source URL/retrieval date/hash and distinguish this real document from synthetic corpus files.
6. **Recordings.** Ten consented questions from the allowed title list and a manifest. Audio stays local and ignored; do not upload it to vendors or manufacture a manifest that claims recordings exist.
7. **Later approved dev/final evaluations.** Preserve comparative arms, planted defects, baselines, error reporting/intervals, split/freeze guards, named human grading, and the one predeclared held-out scoring session. These need their own prerequisites and spending approval. Report POC readiness separately from research closure.

See [`superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md`](superpowers/plans/2026-10-09-milestone-2-corpus-and-question-sets.md) for the original detailed artifact formats. Historical Tasks 1-7 were reported done, 8 partly done, 9-10 awaiting human work, and 11 not started. Verify before repeating that as current status.

### Integrity rules and known dead ends to preserve

- Do not run `evals.blind` again: three recorded batches were already run and later batches mostly repeated questions. Do not inspect blind/held-out question text for tuning.
- Do not loosen the paraphrase rule or exempt list to improve scores. The exempt list is hand-maintained and has no verbs for a reason.
- Every vehicle-specific question must name its vehicle; on-topic unanswerable questions do so at comparable rates. Do not create a label shortcut.
- A question with multiple valid passages keeps multiple gold IDs. Positional IDs can change after headings move; preserve corpus hashes and check references.
- The split uses a word supplied after the pool is final; milestone-1 rows are always dev. Preserve locked corpus/exempt/test hashes and the freeze gate.
- The OSHA PDF's recorded source hash begins `e1d617cf6a59`; use the actual pinned test/source for a full verification. Plain pdftotext interleaved its columns, and scripted OSHA downloads previously returned 403; do not silently replace the stored source.
- Historical shared-doc coordination kept README, CLAUDE, and docs identical on main and milestone-2 through coordinated commits/cherry-picks. This planning-only update is local on uv-fastapi, uncommitted and unsynchronized. Do not automatically commit it, switch branches, cherry-pick, or bypass the owners' coordination rules.

## Completion categories remain separate

Original actionable findings have verified code/test/documentation dispositions.
Supervisor source inspection and execution are not fresh independent acceptance.
Final independent review, physical GUI/audio, live generated/verifier compatibility,
legal release and original human research completion remain explicitly open.
