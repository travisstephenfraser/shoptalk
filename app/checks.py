"""Conservative blocking checks, not a semantic or prompt-injection proof."""

import re
import unicodedata

SPELLED = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|half|quarter|once|twice|thrice|dozen|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|zeroth|thirtieth|fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth|hundredth|thousandth|million|millionth|billion|billionth|double|triple|quadruple|single)\b",
    re.IGNORECASE,
)
# Numeric atoms include identifiers (M12, 5W-30); fragments cannot lend digits.
NUMBER = re.compile(
    r"(?<![\w.,−+-])(?P<atom>[+-]?(?=[A-Za-z0-9./−-]*[0-9])[A-Za-z0-9]+(?:[./−-][A-Za-z0-9]+)*)(?!\w|[./−-][A-Za-z0-9])"
    r"(?P<unit>\s*(?:[A-Za-z°][A-Za-z0-9/°%−-]*|%))?"
)


def sentences(text: str) -> list[str]:
    return [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|[\r\n]+|(?<=;)\s*", text.strip())
        if s.strip()
    ]


def citation_spans(block: dict, sources: list[dict]) -> list[tuple[dict, str]]:
    citations = block.get("citations")
    if citations in (None, []) and not re.search(r"[^\s.!?]", block["text"]):
        # Native Messages can put separators/terminal punctuation after a cited
        # block. They add no claim; any supplied citation must still validate.
        return []
    if not isinstance(citations, list) or not citations:
        raise ValueError("uncited_claim")
    result = []
    for c in citations:
        if not isinstance(c, dict) or c.get("type") != "char_location":
            raise ValueError("unsupported_citation")
        i, a, b = (
            c.get(k) for k in ("document_index", "start_char_index", "end_char_index")
        )
        if any(type(v) is not int for v in (i, a, b)) or not 0 <= i < len(sources):
            raise ValueError("invalid_citation_range")
        text = sources[i]["text"]
        if not 0 <= a < b <= len(text) or c.get("cited_text") != text[a:b]:
            raise ValueError("citation_text_mismatch")
        if c.get("document_title") not in (None, sources[i]["id"]):
            raise ValueError("citation_document_mismatch")
        result.append((c, text[a:b]))
    return result


def answer_claims(content: list[dict], sources: list[dict]) -> list[dict]:
    """Map complete sentences to cited native blocks without rewriting either."""
    if not content or any(
        not isinstance(b, dict)
        or b.get("type") != "text"
        or not isinstance(b.get("text"), str)
        or not b["text"]
        for b in content
    ):
        raise ValueError("invalid_content")
    text = "".join(b["text"] for b in content)
    if not re.search(r"[^\s.!?]", text):
        raise ValueError("invalid_content")
    blocks = []
    offset = 0
    for block in content:
        end = offset + len(block["text"])
        blocks.append((offset, end, citation_spans(block, sources)))
        offset = end
    claims = []
    cursor = 0
    for sentence in sentences(text):
        start = text.index(sentence, cursor)
        end = start + len(sentence)
        evidence = []
        for a, b, spans in blocks:
            if (
                a < end
                and b > start
                and re.search(r"[^\s.!?]", text[max(a, start) : min(b, end)])
            ):
                evidence.extend(t for _, t in spans)
        if not evidence:
            raise ValueError("uncited_claim")
        claims.append({"claim": sentence, "evidence": list(dict.fromkeys(evidence))})
        cursor = end
    return claims


def check_answer(content: list[dict], sources: list[dict]) -> list[str]:
    try:
        claims = answer_claims(content, sources)
    except ValueError as error:
        return [str(error)]
    text = "".join(b["text"] for b in content)
    reasons = []
    if len(claims) > 2:
        reasons.append("too_many_sentences")
    if SPELLED.search(text):
        reasons.append("spelled_number")
    if any(
        unicodedata.category(c).startswith("N") and c not in "0123456789" for c in text
    ) or re.search(r"[0-9][/,⁄∕][0-9]|[−＋－][0-9]", text):
        reasons.append("unsupported_number")
    quantities = list(NUMBER.finditer(text))
    if any(
        c in "0123456789" and not any(q.start() <= i < q.end() for q in quantities)
        for i, c in enumerate(text)
    ):
        reasons.append("unsupported_number")
    offset = 0
    for block in content:
        end = offset + len(block["text"])
        # Tokenize original sources: slicing a citation inside 4.4 or M12 must
        # not create a new 4 or 12 atom. Each supporting range must cover the
        # complete atom, plus the complete unit when the answer supplies one.
        # Preserve citation/quantity order and each native block's own evidence.
        cited_quantities = [
            (quantity, citation["end_char_index"])
            for citation, _ in citation_spans(block, sources)
            for quantity in NUMBER.finditer(sources[citation["document_index"]]["text"])
            if citation["start_char_index"] <= quantity.start("atom")
            and quantity.end("atom") <= citation["end_char_index"]
        ]
        cursor = 0
        for quantity in quantities:
            if not (
                quantity.start() < end
                and quantity.end() > offset
                and re.search(
                    r"[^\s.!?]",
                    text[max(offset, quantity.start()) : min(end, quantity.end())],
                )
            ):
                continue
            for i in range(cursor, len(cited_quantities)):
                cited, citation_end = cited_quantities[i]
                if quantity.group("atom") == cited.group("atom") and (
                    not quantity.group("unit")
                    or (
                        quantity.group() == cited.group()
                        and cited.end() <= citation_end
                    )
                ):
                    cursor = i + 1
                    break
            else:
                reasons.append("number_or_unit_mismatch")
                break
        offset = end
    return list(dict.fromkeys(reasons))


# The first line of a passage is its "vehicle | title | heading" header, never evidence.
HEADER = re.compile(r"\A[^\n|]*\|[^\n|]*\|[^\n]*\n")


def _source_sentences(text: str) -> list[tuple[int, int, str]]:
    start = m.end() if (m := HEADER.match(text)) else 0
    found, cursor = [], start
    for sentence in sentences(text[start:]):
        a = text.index(sentence, cursor)
        found.append((a, a + len(sentence), sentence))
        cursor = a + len(sentence)
    return found


def _clauses(text: str, offset: int = 0) -> list[tuple[int, int]]:
    """Clause spans of a sentence, cut where the context gates cut them."""
    from app import gates

    return [(offset + a, offset + b) for a, b in gates.clause_spans(text)]


def number_bound(
    answer: list[dict],
    citations: list[dict],
    part_words,
    *,
    modifiers=(),
    asked=None,
    vehicles=(),
) -> bool:
    """Every number in a generated clause sits, in a cited source clause, beside its part.

    `answer` is the generated content blocks and `citations` the cited sources (`{"id", "text"}`,
    as for `check_answer`). Each number in the answer, whatever the question asked, must appear
    (with its unit when the answer gives one) inside one of its sentence's citations, in a source
    body sentence that names every question part word, and in a clause of that sentence where a
    question part counts as the gates count it (not the modifier of another part) and that holds
    every part and modifier the answer's own clause says. That source clause must also count
    every question part (as the gates count them) and hold every question modifier (`modifiers`,
    the words said before a part, such as "hold-down"), so an answer that says only "the nuts" or
    "them" still binds to the asked part's own clause. So a broad citation cannot lend the
    slide-pin value to the bracket bolts, "the hold-down nuts" cannot take the terminal nuts'
    4 ft-lb from the same sentence, and a socket size cannot become a bolt's spec. Given the
    parsed question (`asked`, a `gates.Request`), a duration binds only where the gates'
    duration rule lets it (`gates.duration_binds`): a step's duration question takes a duration
    only from a clause that says what it times, and only a question that names the job and
    nothing else takes the overview's whole-job minutes. The answer's clause must also keep the
    source's side and vehicle: a side it says must be the source clause's side (or the source
    title's, when the clause says none), and a vehicle it names must be the source header's (an
    `all vehicles` source fits any). `vehicles` (corpus chunks with a "vehicle") lets a bare name
    such as "the Larch" count; the cited sources' vehicles are always known. A number the answer
    gives without a unit must, for a question that asks a measured kind, be a source value of
    that kind. Run it after `check_answer`; it raises the same ValueError on a bad citation.
    """
    from app import gates  # gates reads checks.sentences, so import here

    vocab = gates.VOCAB
    parts = set(part_words)
    modifiers = set(modifiers)
    duration = re.compile(rf"\b(?:{gates.UNITS['time']})\b", re.IGNORECASE)
    cited_vehicles = [
        {"vehicle": m.group().split("|")[0].strip()}
        for source in citations
        if (m := HEADER.match(source["text"]))
    ]
    parts_vocab = gates.part_vocabulary(vocab, cited_vehicles)
    known_vehicles = cited_vehicles + [{"vehicle": c["vehicle"]} for c in vehicles]
    # A unitless answer number must be a source value of an asked measured kind ("count" takes
    # any noun, so it sets no unit rule).
    measured = (
        [gates.UNITS[k] for k in asked.kinds if k in gates.UNITS and k != "count"]
        if asked is not None and "count" not in asked.kinds
        else []
    )
    kind_unit = (
        re.compile(rf"(?:{'|'.join(measured)})", re.IGNORECASE) if measured else None
    )
    text = "".join(b["text"] for b in answer)
    blocks, offset = [], 0
    for block in answer:
        end = offset + len(block["text"])
        blocks.append((offset, end, [c for c, _ in citation_spans(block, citations)]))
        offset = end

    def bound(quantity, said, sides, named, cited):
        unit = (quantity.group("unit") or "").strip().lower()
        for c in cited:
            source = citations[c["document_index"]]["text"]
            # The source's own title, from its "vehicle | title | heading" header: a job's
            # duration answers only a question whose job phrase names this document's job.
            header = HEADER.match(source)
            title = gates.words(header.group().split("|")[1]) if header else set()
            vehicle = header.group().split("|")[0].strip().lower() if header else ""
            if named and vehicle != "all vehicles" and named != {vehicle}:
                continue
            for a, b, sentence in _source_sentences(source):
                if not parts <= gates.words(sentence):
                    continue
                for ca, cb in _clauses(sentence, a):
                    clause = source[ca:cb]
                    if not parts <= gates._counted(
                        clause.lower(), parts, parts_vocab, vocab
                    ):
                        continue
                    clause_words = gates.words(clause)
                    if not (said | modifiers) <= clause_words:
                        continue
                    if not sides <= (
                        (clause_words & gates.SIDES) or (title & gates.SIDES)
                    ):
                        continue
                    timed = asked is None or gates.duration_binds(
                        asked, gates.words(clause), title
                    )
                    for m in NUMBER.finditer(source):
                        if (
                            ca <= m.start("atom")
                            and m.end("atom") <= cb
                            and c["start_char_index"] <= m.start("atom")
                            and m.end("atom") <= c["end_char_index"]
                            and m.group("atom") == quantity.group("atom")
                            and (
                                (m.group("unit") or "").strip().lower() == unit
                                if unit
                                else kind_unit is None
                                or bool(
                                    kind_unit.fullmatch((m.group("unit") or "").strip())
                                )
                            )
                            and (timed or not duration.search(m.group()))
                        ):
                            return True
        return False

    cursor = 0
    for sentence in sentences(text):
        start = text.index(sentence, cursor)
        end = cursor = start + len(sentence)
        cited = [c for a, b, cs in blocks if a < end and b > start for c in cs]
        # "On the Larch, tighten ..." and "At the rear, tighten ..." split off the vehicle or side
        # as a clause of their own, so a clause that says neither takes its sentence's.
        whole = gates.request(sentence, known_vehicles, vocab)
        for ca, cb in _clauses(sentence, start):
            clause = text[ca:cb]
            request = gates.request(clause, known_vehicles, vocab)
            said = set(request.parts | request.literal)
            sides = set(request.sides or whole.sides)
            named = set(request.named | whole.named)
            for quantity in NUMBER.finditer(clause):
                if not bound(quantity, said, sides, named, cited):
                    return False
    return True
