Execute the disposable desktop POC plan using bounded, supervisor-led
subagent development.

Workspace:
  /home/ktsg/school/cs160/final-project/cs160-delightfully-ai

Read first:
  ../AGENTS.md
  CLAUDE.md
  docs/HANDOFF.md
  docs/superpowers/plans/2026-10-27-disposable-desktop-poc.md

This prompt authorizes implementation and delegation as described below.
It supersedes the plan/handoff statements that execution is awaiting
authorization, but does not override their safety or evaluation rules.

Intent
------
Build one coherent, end-to-end first iteration. It is intentionally
disposable and may later be partly or completely replaced.

Optimize for:
- Minimal interaction with me.
- Readable, straightforward, high-quality code.
- Working integration and consequential tests.
- Clear evidence about what works and what remains unverified.

Do not optimize for a reusable platform, speculative abstractions, or
production infrastructure. Make routine engineering decisions yourself.
Do not ask for approval after each task.

Scope
-----
Follow the saved plan:
- uv, FastAPI, SQLite FTS5, existing Jev/Claude code.
- A separate Svelte 5 + TypeScript + Vite + Tauri desktop host.
- Local whisper.cpp transcription through a maintained binding.
- Explicit direct/OpenRouter provider choices.
- Linux x86-64 first; macOS Apple Silicon where build/test access exists.

Vector databases, embeddings, and hybrid retrieval are excluded.
Do not reintroduce them.

Permissions
-----------
You may:
- Implement both repositories.
- Create the planned sibling desktop repository if it does not exist.
- Install project-local dependencies and perform native builds.
- Download the single base.en model from a trusted upstream source,
  pinned to a specific artifact/revision and checked against an upstream
  checksum. Keep it outside Git and prevent implicit model downloads.
- Delegate implementation and read-only review within the boundaries below.

You may NOT:
- Make paid model/API calls or run paid evaluations. The execution budget
  for agent-initiated live calls is zero, even if credentials are present.
- Download additional models.
- Make privileged/global system changes.
- Commit, push, deploy, sign releases, or rewrite Git history.
- Automatically merge/cherry-pick shared milestone-2 work.
- Upload real workplace material or worker audio.
- Fabricate human checks, recordings, grading, or platform verification.

Report missing system prerequisites rather than installing them globally.
Continue independent work when external prerequisites are unavailable.

Execution approach
------------------
1. Inspect the current branch, working tree, tools, and instructions.
   Preserve all existing work. The saved plan and handoff may be
   uncommitted/untracked; do not commit, stash, clean, or discard them
   merely to make agent/worktree tooling happy.

2. Establish the shared contract and early packaging proof first.

3. Then use at most two concurrent implementation workers:
   - Backend worker: Python, providers, pipeline, transcription, API.
   - Desktop worker: Svelte, audio capture, Rust supervisor, host integration.

   Use one writer per repository/worktree, including yourself.
   The current backend checkout may be owned exclusively by its worker;
   separate repositories are sufficient isolation for these two lanes.
   Do not edit a worker-owned checkout concurrently.

4. Let desktop work use an explicit fake transport while the real backend
   is being completed. Never disguise fake results as live model output.

5. Retain/resume workers where useful rather than launching a fresh agent
   for every checkbox. Children must not delegate further.

6. Integrate the real application, run verification, obtain a fresh
   read-only final review, and address consequential findings.

7. Follow the native subagent workflow rules. If a launch/runtime fails,
   report the exact failure and partial state; do not silently switch to
   another CLI or execution mechanism.

Correctness and verification
----------------------------
Use test-first development for behavioral changes. Keep tests offline
and use the existing fake/local HTTP patterns.

Preserve strict Jev validation, exact provider-specific model identities,
citations, synthetic-data warnings, deadlines, and evaluation guards.
Do not weaken these to make an integration pass.

Keep audio local. Require explicit recording and transcript correction
before asking the text pipeline. Do not claim that cancellation reverses
an already submitted vendor request.

Verify the packaged backend outside the checkout. Verify actual Tauri
startup and microphone behavior when hardware/GUI access permits.
Browser mocks do not prove native integration; Linux tests do not prove
macOS support.

No live model calls means live provider compatibility may remain
unverified. Implement the paths and offline coverage, then report that
gap honestly rather than substituting models or claiming success.

Do not let unavailable human research checks block unrelated application
work. Preserve their requirements in one consolidated checklist.

Interaction policy
------------------
Proceed autonomously within these permissions.

Interrupt me only for:
- Conflicting/destructive local changes.
- A fundamental incompatibility requiring a scope change.
- A permission boundary that prevents essential progress.

Otherwise choose reasonable defaults, continue independent work, and
collect external limitations for the final report.

Completion
----------
Review both repositories and remove unnecessary abstractions/dependencies.
Update setup documentation and the existing single docs/HANDOFF.md.

Finish with:
- What was implemented and where.
- Exact setup/run commands.
- Tests/builds actually run and their outcomes.
- Packaged artifacts and platforms actually verified.
- Known failures and unverified capabilities.
- One consolidated list of remaining human/external actions.

Distinguish:
1. Offline implementation verification.
2. Packaged desktop/audio verification.
3. Live provider verification.
4. Original research milestone closure.

Do not claim any category complete based on evidence from another.
Do not commit or push.
