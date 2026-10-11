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
