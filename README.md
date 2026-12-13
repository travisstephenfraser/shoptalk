# ShopTalk

**A shop's own answers, out loud, mid-job.**

ShopTalk is for hands-on workers who need one detail in the middle of a job. Ask by voice or by
typing, and it answers in a sentence or two from the shop's own documents, with the source. When
the documents don't have the answer, it says so and offers to send the question to the crew. A
coworker answers, a lead approves, and the answer is filed as a note on the shop's document.

It is a course prototype by Team 20 (Delightfully.ai) for CS 160/260A at UC Berkeley: Travis
Fraser, Matt Cullen, Cynthia Pan, Keshav Tiwari and Patrick Lau. Most of the code was written with
AI coding tools (mainly Claude Code), from our own pipeline design.

> **Every torque, thickness and procedure in the shop documents is invented.** Never use one on a
> real vehicle. One document, an OSHA brake-safety bulletin, is real.

| Ask | Not in the documents | Approve |
|---|---|---|
| <img src="docs/screenshots/01-ask.png" width="220" alt="An answer: the number first, then the sentence, the source and a warning"> | <img src="docs/screenshots/02-miss.png" width="220" alt="A plain miss with Send to the shop as the main action"> | <img src="docs/screenshots/03-approve.png" width="220" alt="The lead's stack of answers to approve, edit or reject"> |

## Try it

| | What you get | Key needed |
|---|---|---|
| **Hosted demo:** <https://shoptalk-mockups.vercel.app/app> | The full interface on scripted answers | No, but it asks for the team code in our report |
| **Local demo** (below) | The same, on your computer | No |
| **Live app** (below) | Real Jev and Claude calls | Yes |

You need [uv](https://docs.astral.sh/uv/), Node.js (tested on v26.4.0) and
[pnpm](https://pnpm.io/) 12. uv installs Python 3.13 if you don't have it.

```bash
git clone https://github.com/travisstephenfraser/shoptalk.git
cd shoptalk
uv sync --locked --python 3.13 --group test
pnpm --dir web install --frozen-lockfile
pnpm --dir web build

# Local demo: scripted answers, no key, no network calls
uv run --locked python -m app.testing_app --mode team --port 5058
# open http://127.0.0.1:5058/
```

In the local demo, pick the Tarn sedan and ask "what's the torque on the rear caliper bracket
bolts", or "What's the torque on the rear wheel bearing nut?" to see a miss.

## Run it live with your API key

The app reads the keys in [`app/config.py`, lines 134 to 136](app/config.py#L134-L136). You don't
edit that file; put the key in a settings file instead:

```bash
install -m 600 /dev/null "$HOME/.shoptalk-settings.env"
```

Add these lines to it. Both provider lines are required; a key alone doesn't switch providers.

```
JEV_PROVIDER=openrouter
CLAUDE_PROVIDER=openrouter
OPENROUTER_API_KEY=<your key>
```

```bash
uv run --locked python -m app.web --mode team --data-dir "$PWD/data/web" \
  --settings "$HOME/.shoptalk-settings.env" --roster "$PWD/roster.example.json" \
  --static "$PWD/web/dist"
# open http://127.0.0.1:5057/
```

To use separate keys, set `JEV_PROVIDER=typesafe` with `TYPESAFE_API_KEY`, and
`CLAUDE_PROVIDER=anthropic` with `ANTHROPIC_API_KEY`. Typing works with just the keys. Voice also
needs a local Whisper model file (`ggml-base.en.bin`), passed with `--model-path`.

**Expect a cautious app.** Many live questions come back "Not in the manuals"; see
[Known limits](#known-limits). Picking a vehicle first helps.

## How it works

```
 question (voice or typed)
   |  Whisper, on the device        voice becomes text
   |  keyword search (SQLite FTS5)  top 12 passages; no match, no model call
   |  Jev (classifier)              question type, and the passage that answers it, or none
   |  safety gates (code)           right job, side, part and vehicle?
   |  Claude Haiku 5.5              two sentences at most, from that one passage, cited
   |  checks (code, then Jev)       numbers match the source; every sentence is supported
   v
 answer with its source,  or  "Not in the manuals" -> crew answers -> lead approves -> note in Docs
```

The rule behind it: a model may say less, never more. The checks can block an answer but never
rescue one, and safety warnings are quoted word for word. A coworker's answer is never sent to a
model and never shown in Ask; once approved, it appears as a note in Docs.

| Path | What it holds |
|---|---|
| `app/` | Backend: the pipeline, gates, checks, question board and web server (Python, FastAPI) |
| `web/` | Front end (Svelte 5, Vite) |
| `corpus/` | The 16 shop documents |
| `prompts/` | Prompts, model names, limits and thresholds |
| `evals/`, `docs/results/` | Test questions and measured results |
| `docs/` | Design, plans and guides; start with [`docs/web-app.md`](docs/web-app.md) |

## Tests

```bash
uv run --locked python -W error::ResourceWarning -m unittest discover -s tests -t .
pnpm --dir web test && pnpm --dir web check
pnpm --dir web build && pnpm --dir web e2e     # needs Google Chrome installed
```

On December 13, 2026: 597 backend tests ran, with 586 passing and 11 skipped because they read the
reserved question pool. All 292 front-end tests passed. The browser suite (222 tests) last passed
on December 4. Every test runs on scripted model replies, so no key is needed.

## Known limits

- **The live app is too cautious.** A teammate asked it nine questions with a real key, and all
  nine came back "not in the manuals". In a separate offline check, we handed the safety gates the
  correct passage for 20 questions the documents do answer, with the vehicle selected: 11 passed,
  1 asked "which one?", and 8 were refused.
- **No live answer recorded.** The answer and verify steps are tested only on scripted replies.
- **The measurements are small.** On 25 questions over 41 passages, search found the right passage
  for 20 of 20 answerable questions and Jev picked it for 19. One person wrote both the documents
  and the questions. See [`docs/historical-readme.md`](docs/historical-readme.md#milestone-1-results).
- **No target worker has used it**, and voice hasn't been tested on real shop speech.
- **Approved notes don't reach spoken answers yet.**
- **It runs on one computer.** Roles are simulated, and there is no real sign-in.

## Privacy

Voice is transcribed on the device. In the live app, the question text and the passages it might
match go to the AI providers. Keys stay in your settings file, outside this folder.

## License

[MIT](LICENSE). This is a finished course project and isn't taking outside contributions.
