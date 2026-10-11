"""The real document: comparing text against its source word for word."""

import re

DOC = "osha-brake-clutch-asbestos"

# Lines of corpus/sources/osha-shib-072606.txt that are in no chunk, as (first, last) counted
# from 1. tests/test_corpus.py pins that file by hash, so these numbers cannot drift.
OMITTED = (
    (1, 11),  # the page 1 masthead, left half
    (42, 80),  # footnotes (left half), masthead (right half), and the notice box
    (94, 99),  # footnotes (right half), which land in the middle of a sentence
)


def squash(text):
    """The text with every space, line break and hyphen removed, so only the words are compared."""
    return re.sub(r"[\s\-]+", "", text)


def body_text(source, omitted=OMITTED):
    """The extracted text without the omitted lines and the page numbers."""
    skip = {n for first, last in omitted for n in range(first, last + 1)}
    # Split on "\n" only. The extraction ends each page with a form feed, and splitlines()
    # would count that as a line break and shift every number after it.
    kept = (
        line
        for n, line in enumerate(source.split("\n"), 1)
        if n not in skip and not re.fullmatch(r"\d", line.strip())
    )
    return "\n".join(kept)


def missing(lines, source, omitted=OMITTED):
    """The lines that are not in the source word for word."""
    whole = squash(body_text(source, omitted))
    return [line for line in lines if squash(line) not in whole]


FIELDS = ("id", "text", "gold", "answer", "quote", "page")


def problems(rows, chunks, source, omitted=OMITTED):
    """Every way an anchor row fails to be checkable against the source."""
    bodies = {c["id"]: squash(c["body"]) for c in chunks if c["doc"] == DOC}
    whole = squash(body_text(source, omitted))
    found = []
    for row in rows:
        name = row.get("id", "?")
        absent = [f for f in FIELDS if f not in row]
        if absent:
            found.append(f"{name}: missing fields {absent}")
            continue
        quote = squash(row["quote"])
        if not row["gold"] or any(g not in bodies for g in row["gold"]):
            found.append(f"{name}: gold must name chunks of the real document")
        elif not any(quote in bodies[g] for g in row["gold"]):
            found.append(f"{name}: the quote is not in a gold chunk")
        if quote not in whole:
            found.append(f"{name}: the quote is not in the source word for word")
        if squash(row["answer"]).lower() not in quote.lower():
            found.append(f"{name}: the answer is not in the quote")
        if row["page"] not in range(1, 6):
            found.append(f"{name}: page must be 1 to 5")
        if bool(row.get("checked_by")) != bool(row.get("checked")):
            found.append(f"{name}: checked_by and checked go together")
    return found
