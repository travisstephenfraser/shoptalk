"""The keyword shortlist: a spoken question in, the best-matching chunks out.

A transcript is free text, and FTS5 reads `'`, `?`, `-` and words like AND as query syntax. So a
question is cut down to letters and digits, each term is quoted, and the terms are joined with OR.
"""

import re

# Words that carry no meaning for a search. Direction words (up, down, out, off, under, back) are
# kept: in a shop they change the answer.
STOPWORDS = frozenset(
    """
    a an the this that these those it its
    i me my we us our you your he she his her they them their
    is are was were be been am do does did done can could should would will shall may might must
    have has had
    what which who whom whose when where why how
    to of on in at for from with by as about into than then there here
    and or but if so not no yes just
    go going gonna
    s t d m re ll ve
    """.split()
)

# A misheard or run-together word brings along the word that was meant. The original is kept.
ALIASES = {
    "break": ["brake"],
    "breaks": ["brakes"],
    "caliber": ["caliper"],
    "5w30": ["5w", "30"],
}


def terms(question):
    """The search terms of a question, in order, with aliases after the word they stand for."""
    found = []
    for word in re.findall(r"[a-z0-9]+", question.lower()):
        if word not in STOPWORDS:
            found.append(word)
            found.extend(ALIASES.get(word, ()))
    return found


def build_query(question):
    """An FTS5 query for the question, or None when it has no content word."""
    found = terms(question)
    return " OR ".join(f'"{term}"' for term in found) if found else None


def shortlist(conn, question, k=12, *, vehicle=None):
    """Up to `k` chunks for the question, best match first. Empty when no content word matches.

    With `vehicle`, only that vehicle's chunks and the chunks written for all vehicles are kept,
    before the cap, so the filter never shortens the list below what the vehicle has to offer.
    """
    query = build_query(question)
    if query is None:
        return []
    scope = "" if vehicle is None else "and (c.vehicle = ? or c.vehicle = 'all vehicles')"
    rows = conn.execute(
        f"""
        select c.id, c.doc, c.title, c.vehicle, c.section, c.type, c.body, c.system, c.synthetic
        from chunks_fts join chunks c on c.id = chunks_fts.id
        where chunks_fts match ? {scope}
        order by chunks_fts.rank
        limit ?
        """,
        (query, k) if vehicle is None else (query, vehicle, k),
    ).fetchall()
    keys = ("id", "doc", "title", "vehicle", "section", "type", "body", "system", "synthetic")
    return [{**dict(zip(keys, row)), "synthetic": bool(row[8])} for row in rows]
