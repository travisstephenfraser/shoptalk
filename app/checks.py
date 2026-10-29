"""Conservative blocking checks, not a semantic or prompt-injection proof."""

import re

SPELLED = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|half|quarter)\b",
    re.IGNORECASE,
)
NUMBER = re.compile(
    r"(?<!\w)[+-]?\d+(?:\.\d+)?(?:\s*(?:[A-Za-z°][A-Za-z0-9/°%−-]*|%))?"
)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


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
    quantities = list(NUMBER.finditer(text))
    offset = 0
    for block in content:
        end = offset + len(block["text"])
        quoted = " ".join(t for _, t in citation_spans(block, sources))
        # Match complete quantities across native block boundaries, but require
        # each contributing block's own citations to support the whole quantity.
        # Preserve within-block quantity order; other claims cannot lend numbers.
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
            match = re.search(
                r"(?<!\w)" + re.escape(quantity.group()) + r"(?!\w)", quoted[cursor:]
            )
            if match is None:
                reasons.append("number_or_unit_mismatch")
                break
            cursor += match.end()
        offset = end
    return list(dict.fromkeys(reasons))
