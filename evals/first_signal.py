"""The first signal: three numbers on the same rows, to decide whether to go on.

  1. keyword shortlist recall at 12
  2. Jev's top pick, in both request shapes
  3. the whole corpus in one Claude prompt, with no retrieval

Run:  python -m evals.first_signal      (paid: a few cents of Jev and Claude)

The corpus and the questions have one author, so these numbers are directional only.
"""

import json
import sqlite3
import statistics
import sys
import time
from contextlib import closing
from pathlib import Path

from app import claude, db, jev, retrieve
from evals import score

ROOT = Path(__file__).resolve().parent.parent
K = 12
FEWEST_ROWS_TO_JUDGE = 5  # below this, one repeated answer proves nothing


def _usable(arm):
    return not arm.get("error")


def summarise(results):
    """Counts as (hits, rows) pairs. An arm's errors leave its rates and are counted apart."""
    answerable = [r for r in results if r["gold"]]
    unanswerable = [r for r in results if not r["gold"]]
    if not answerable:
        raise ValueError("no answerable rows, so there is nothing to score")
    found = [r for r in answerable if set(r["shortlist"]) & set(r["gold"])]
    s = {
        "rows": len(results),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "shortlist_recall": (len(found), len(answerable)),
        "keyword_top1": (
            sum(
                bool(r["shortlist"]) and r["shortlist"][0] in r["gold"]
                for r in answerable
            ),
            len(answerable),
        ),
        "jev_pick": {},
        "type_right": {},
        "errors": {},
        "answered_unanswerable": {},
        "misses": {"shortlist": [r["id"] for r in answerable if r not in found]},
    }

    def arm_counts(name, arm):
        # A row whose shortlist was empty stays in: the pipeline would have said it does not know.
        scored = [r for r in answerable if _usable(arm(r))]
        unscored = [r for r in unanswerable if _usable(arm(r))]
        s["errors"][name] = sum(not _usable(arm(r)) for r in results)
        s["misses"][name] = [r["id"] for r in scored if arm(r)["pick"] not in r["gold"]]
        s["answered_unanswerable"][name] = (
            sum(arm(r)["pick"] is not None for r in unscored),
            len(unscored),
        )
        return len(scored) - len(s["misses"][name]), len(scored)

    for shape in jev.SHAPES:
        s["jev_pick"][shape] = arm_counts(shape, lambda r, shape=shape: r["jev"][shape])
        asked = [
            r
            for r in results
            if _usable(r["jev"][shape]) and not r["jev"][shape].get("skipped")
        ]
        s["type_right"][shape] = (
            sum(r["jev"][shape]["type"] == r["type"] for r in asked),
            len(asked),
        )
    s["claude_pick"] = arm_counts("claude", lambda r: r["claude"])
    signal = lambda rows: sorted(
        r["jev"]["state"]["answerable"]
        for r in rows
        if "answerable" in r["jev"]["state"]
    )
    s["answerable_signal"] = {
        "answerable": signal(answerable),
        "unanswerable": signal(unanswerable),
    }
    return s


def check_degenerate(results):
    """Raise when an arm gave one answer for every row: that is the measurement reading itself."""
    arms = {"Jev (options)": lambda r: r["jev"]["options"], "Jev (state)": lambda r: r["jev"]["state"], "Claude": lambda r: r["claude"]}
    for name, arm in arms.items():
        answered = [
            arm(r)
            for r in results
            if r["gold"] and _usable(arm(r)) and not arm(r).get("skipped")
        ]
        if (
            len(answered) >= FEWEST_ROWS_TO_JUDGE
            and len({a["pick"] for a in answered}) == 1
        ):
            raise RuntimeError(
                f"{name} named the same passage ({answered[0]['pick']!r}) for all {len(answered)} answerable rows"
            )
        types = [a["type"] for a in answered if "type" in a]
        if (
            len(types) >= FEWEST_ROWS_TO_JUDGE
            and len(set(types)) == 1
            and len({r["type"] for r in results if r["gold"]}) > 1
        ):
            raise RuntimeError(
                f"{name} gave the type {types[0]!r} for all {len(types)} rows"
            )


def report(s):
    """The summary as it is printed."""
    pair = lambda p: score.rate(*p)
    count = lambda p: f"{p[0]} of {p[1]}"
    numbers = lambda values: " ".join(f"{v:.2f}" for v in values) or "(none)"
    return "\n".join(
        [
            f"First signal: {s['rows']} rows, {s['answerable']} answerable and {s['unanswerable']} unanswerable.",
            "One author wrote the corpus and the questions, and the corpus is synthetic: directional only.",
            "",
            f"1. Shortlist recall at {K}                      {pair(s['shortlist_recall'])}",
            f"   Keyword top 1 alone                         {pair(s['keyword_top1'])}",
            f"2. Jev top pick, passages as option text       {pair(s['jev_pick']['options'])}",
            f"   Jev top pick, passages in the state         {pair(s['jev_pick']['state'])}",
            f"3. Whole corpus in one Claude prompt           {pair(s['claude_pick'])}",
            "",
            "Unanswerable rows that got an answer anyway:",
            f"   Jev, option text {count(s['answered_unanswerable']['options'])}"
            f" | Jev, in the state {count(s['answered_unanswerable']['state'])}"
            f" | Claude {count(s['answered_unanswerable']['claude'])}",
            "",
            '"Does any passage answer this?" (state shape), each row\'s value, sorted:',
            f"   answerable rows    {numbers(s['answerable_signal']['answerable'])}",
            f"   unanswerable rows  {numbers(s['answerable_signal']['unanswerable'])}",
            "",
            f"Type label right: option text {pair(s['type_right']['options'])} | in the state {pair(s['type_right']['state'])}",
            f"Errors, left out of every rate: {', '.join(f'{k} {v}' for k, v in s['errors'].items())}",
            f"Misses: {'; '.join(f'{k} {v}' for k, v in s['misses'].items())}",
        ]
    )


def load_env(path):
    env = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            env[key.strip()] = value.strip().strip("\"'")
    return env


def ask_jev(client, question, shortlist, prompt, shape):
    if not shortlist:
        return {"pick": None, "type": None, "skipped": True}
    request, tags = jev.build_ask(question, shortlist, prompt, shape=shape)
    started = time.perf_counter()
    try:
        reply = client.call(request)
        jev.validate(request, reply.answers, reply.model)
    except (
        jev.Temporary,
        jev.Rejected,
        jev.Invalid,
    ) as e:  # Fatal is not caught: a bad key ends the run
        return {"pick": None, "type": None, "error": f"{type(e).__name__}: {e}"[:200]}
    answers = reply.answers
    out = {
        "pick": score.picked(answers["passage"], tags),
        "type": answers["type"]["choice"],
        "p_none": round(answers["passage"]["probabilities"]["none"], 3),
        "p_top": round(max(answers["passage"]["probabilities"].values()), 3),
        "ms": round(1000 * (time.perf_counter() - started)),
        "input_tokens": reply.input_tokens,
    }
    if "answerable" in answers:
        out["answerable"] = round(answers["answerable"]["noul"], 3)
    return out


def ask_claude(client, question, chunks, system):
    started = time.perf_counter()
    try:
        content = client.messages(claude.whole_corpus_body(question, chunks, system))
    except claude.Failed as e:
        return {"pick": None, "error": str(e)[:200]}
    text = "".join(
        b.get("text", "")
        for b in content
        if isinstance(b, dict) and b.get("type") == "text"
    ).strip()
    return {
        "pick": None
        if text == "NONE"
        else score.first_cited(content, [c["id"] for c in chunks]),
        "text": text,
        "ms": round(1000 * (time.perf_counter() - started)),
    }


def run(rows, conn, jev_client, claude_client, prompt, system):
    chunks = [
        dict(zip(("id", "title", "section", "body"), r))
        for r in conn.execute(
            "select id, title, section, body from chunks order by rowid"
        )
    ]
    results = []
    for row in rows:
        shortlist = retrieve.shortlist(conn, row["text"], K)
        results.append(
            {
                **row,
                "shortlist": [c["id"] for c in shortlist],
                "jev": {
                    shape: ask_jev(jev_client, row["text"], shortlist, prompt, shape)
                    for shape in jev.SHAPES
                },
                "claude": ask_claude(claude_client, row["text"], chunks, system),
            }
        )
        print(".", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    return results


def main():
    env = load_env(ROOT / ".env")
    rows = [
        json.loads(line)
        for line in (ROOT / "evals" / "first_signal.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    (ROOT / "data").mkdir(exist_ok=True)
    counts = db.ingest(ROOT / "corpus", ROOT / "data" / "first_signal.db")
    print(
        f"corpus: {sum(counts.values())} chunks ({', '.join(f'{v} {k}' for k, v in sorted(counts.items()))})"
    )
    with closing(sqlite3.connect(ROOT / "data" / "first_signal.db")) as conn:
        results = run(
            rows,
            conn,
            jev.Client(env.get("TYPESAFE_API_KEY")),
            claude.Client(env.get("ANTHROPIC_API_KEY"), timeout=30),
            json.loads((ROOT / "prompts" / "ask-v1.json").read_text(encoding="utf-8")),
            (ROOT / "prompts" / "baseline-v1.txt").read_text(encoding="utf-8").strip(),
        )
    out = ROOT / "evals" / "out"
    out.mkdir(exist_ok=True)
    saved = out / f"first_signal-{time.strftime('%Y%m%d-%H%M%S')}.json"
    saved.write_text(
        json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    check_degenerate(results)
    print(report(summarise(results)))
    median = lambda values: (
        f"{statistics.median(values):.0f} ms" if values else "no timings"
    )
    timings = {
        shape: [r["jev"][shape]["ms"] for r in results if "ms" in r["jev"][shape]]
        for shape in jev.SHAPES
    }
    print(
        f"\nMedian time per call: Jev option text {median(timings['options'])}, Jev in the state {median(timings['state'])}, "
        f"Claude whole corpus {median([r['claude']['ms'] for r in results if 'ms' in r['claude']])}"
    )
    print(f"Every row's answers are in {saved.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
