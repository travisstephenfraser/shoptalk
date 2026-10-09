"""Scoring helpers: an interval for every rate, and the two ways an answer names a chunk."""

import math


def wilson(hits, rows, z=1.959964):
    """The 95% Wilson interval for `hits` out of `rows`, as (low, high)."""
    if rows <= 0 or not 0 <= hits <= rows:
        raise ValueError(f"cannot score {hits} hits out of {rows} rows")
    p, z2 = hits / rows, z * z
    centre = (p + z2 / (2 * rows)) / (1 + z2 / rows)
    half = z * math.sqrt(p * (1 - p) / rows + z2 / (4 * rows * rows)) / (1 + z2 / rows)
    return (0.0 if hits == 0 else centre - half), (
        1.0 if hits == rows else centre + half
    )


def rate(hits, rows):
    """A rate as it is printed: the count, the percent, and the interval beside it."""
    if rows == 0:
        return "0/0 (no rows)"
    low, high = wilson(hits, rows)
    return f"{hits}/{rows} = {round(100 * hits / rows)}% ({round(100 * low)} to {round(100 * high)})"


def picked(answer, tags):
    """The chunk id Jev's passage answer names, or None when it chose `none`."""
    return tags.get(answer["choice"])


def first_cited(content, chunk_ids):
    """The chunk the first citation in Claude's answer points at, or None when it cites nothing."""
    for block in content:
        for citation in (
            (block.get("citations") or []) if isinstance(block, dict) else []
        ):
            index = citation.get("document_index")
            if type(index) is int and 0 <= index < len(chunk_ids):
                return chunk_ids[index]
    return None
