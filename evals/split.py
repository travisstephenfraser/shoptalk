"""The dev and test split, and the lock that keeps the test rows closed and unchanged.

Run once:  python -m evals.split <word>     (the word is Travis's, given when the pool is final)

The split is by hash, salted with that word, so nobody knows which rows are test rows while
the rows are being written.
"""

import hashlib
import json
import sys
from pathlib import Path

from app import db
from evals import paraphrase, questions

ROOT = Path(__file__).resolve().parent.parent
TEST_QUOTA = {"paraphrase": 40, "direct": 20, "confuser": 20, "unanswerable": 20}
WIDEST_VEHICLE_GAP = 0.15


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _row_hash(row):
    return _sha(json.dumps(row, sort_keys=True, ensure_ascii=False))


def _dump(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def paths(root=ROOT):
    evals = Path(root) / "evals"
    return {
        "pool": evals / "pool.jsonl",
        "dev": evals / "questions.dev.jsonl",
        "test": evals / "questions.test.jsonl",
        "lock": evals / "split.lock.json",
        "freeze": evals / "freeze.json",
        "exempt": evals / "exempt.txt",
        "m1": evals / "first_signal.jsonl",
    }


def corpus_digest(corpus_dir):
    """One hash over every corpus file. Chunk ids are positional, so any edit can move an answer."""
    files = sorted(Path(corpus_dir).glob("*.md"))
    return _sha("".join(f"{p.name}:{_file_sha(p)}\n" for p in files))


def assign(rows, salt):
    """Split by salted hash: within each kind, the new rows with the smallest hashes are test.

    A milestone 1 row is always dev. It has been run and read, so it can never be held back.
    """
    if not salt:
        raise ValueError(
            "the split needs a word that was not known while the rows were written"
        )
    rank = lambda row_id: _sha(f"{salt}:{row_id}")
    done = {"dev": [r["id"] for r in rows if r["by"] == "m1"], "test": []}
    for kind, quota in TEST_QUOTA.items():
        fresh = sorted(
            (r["id"] for r in rows if r["kind"] == kind and r["by"] != "m1"), key=rank
        )
        if len(fresh) < quota:
            raise ValueError(
                f"{kind}: {len(fresh)} new rows, and the test set needs {quota}"
            )
        done["test"] += fresh[:quota]
        done["dev"] += fresh[quota:]
    if len(done["dev"]) + len(done["test"]) != len(rows):
        raise ValueError("a row has a kind the split does not know")
    return {name: sorted(ids) for name, ids in done.items()}


def lock(salt, root=ROOT):
    """Check the pool, write the two split files and the lock, and remove the pool. Runs once."""
    p, corpus = paths(root), Path(root) / "corpus"
    if p["lock"].exists():
        raise FileExistsError(
            "the split is already locked; a new split is a new test set"
        )
    rows = questions.read(p["pool"])
    chunks = db.read_corpus(corpus)
    questions.check(rows, chunks)
    broken = paraphrase.problems(rows, chunks, paraphrase.read_exempt(p["exempt"]))
    marked = sorted(r["id"] for r in rows if r["by"] == "m1")
    if marked != sorted(r["id"] for r in questions.read(p["m1"])):
        broken.append("the rows marked m1 are not exactly the milestone 1 rows")
    named, absent = questions.vehicle_gap(rows, chunks)
    if abs(named - absent) > WIDEST_VEHICLE_GAP:
        broken.append(
            f"{named:.0%} of answerable rows name a vehicle and {absent:.0%} of on-topic "
            "unanswerable rows do, so the vehicle word gives the answer away"
        )
    if broken:
        raise ValueError("\n".join(broken))
    done = assign(rows, salt)
    by_id = {r["id"]: r for r in rows}
    record = {
        "salt": salt,
        "corpus": corpus_digest(corpus),
        "exempt": _file_sha(p["exempt"]),
        "dev": done["dev"],
        "test": {i: _row_hash(by_id[i]) for i in done["test"]},
    }
    p["dev"].write_text(_dump(by_id[i] for i in done["dev"]), encoding="utf-8")
    p["test"].write_text(_dump(by_id[i] for i in done["test"]), encoding="utf-8")
    p["lock"].write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    p["pool"].unlink()
    return done


def verify(root=ROOT):
    """Raise unless the corpus, the exempt list and both split files are what the lock recorded."""
    p = paths(root)
    record = json.loads(p["lock"].read_text(encoding="utf-8"))
    if corpus_digest(Path(root) / "corpus") != record["corpus"]:
        raise RuntimeError(
            "the corpus changed after the split was locked, so gold ids may point at other passages"
        )
    if _file_sha(p["exempt"]) != record["exempt"]:
        raise RuntimeError("the exempt list changed after the split was locked")
    if sorted(r["id"] for r in questions.read(p["dev"])) != record["dev"]:
        raise RuntimeError("the dev rows are not the rows the lock recorded")
    if {r["id"]: _row_hash(r) for r in questions.read(p["test"])} != record["test"]:
        raise RuntimeError(
            "a test row was added, removed or edited after the split was locked"
        )


def load(name, root=ROOT):
    """The rows of one split, for a run. The test rows stay closed until the freeze names this lock."""
    p = paths(root)
    if name not in ("dev", "test"):
        raise ValueError(f"no split called {name!r}")
    if name == "test":
        freeze = (
            json.loads(p["freeze"].read_text(encoding="utf-8"))
            if p["freeze"].exists()
            else {}
        )
        if freeze.get("lock") != _file_sha(p["lock"]):
            raise RuntimeError(
                "the test rows are closed until evals/freeze.json names this lock"
            )
    verify(root)
    return questions.read(p[name])


def structure_rows(root=ROOT):
    """Every row, for structure checks only: the pool before the lock, both split files after.

    Never score these. After the lock they include the test rows.
    """
    p = paths(root)
    if p["pool"].exists():
        return questions.read(p["pool"])
    return questions.read(p["dev"]) + questions.read(p["test"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m evals.split <word>")
    result = lock(sys.argv[1])
    print(f"locked: {len(result['dev'])} dev rows, {len(result['test'])} test rows")
    print(f"lock sha256: {_file_sha(paths()['lock'])}")
