"""Context and ambiguity gates: may this picked passage answer this question, in this context?

This replaces Patrick's `_context` and `_unambiguous` (frozen in `tests/fixtures/gates_baseline.py`)
for the 16-document corpus. It is safety logic: it decides whether ShopTalk may show one document's
number at all. Every change is measured case by case against the frozen copy
(`tests/test_gates.py`, `docs/results/gate-flips.md`).

The rule, in order:

1. A vehicle said in the question that differs from the chip is `context_mismatch`.
2. Patrick's context rule, over `words()`: the pick's vehicle must fit every named vehicle (the chip
   counts as named; an `all vehicles` document fits any), and every requested part and side word
   must appear in the pick's passage.
3. The request must name a part from the vocabulary, and the pick must bind it in **one span** (a
   body sentence, never the heading):
   - every requested part word is in the span; for a request that asks for no number it may be
     in the document title instead (the title scopes every sentence of its document, but a value
     binds only to parts its own sentence names);
   - for a request that asks for no number, an operation the question says ("hang", "loosen",
     "where does it go"; the groups in `prompts/gates-v1.txt`) is said in the span too, beside a
     part the span itself names;
   - a "why" question binds only background or hazard sections;
   - every modifier said before a part ("spark" plugs, "timing" belt, "drain" plug) and the word
     after "what"/"which" ("what brand") are in the span itself;
   - a requested side is the side the span gives a requested part ("the front caliper"), or the
     title's when the span gives none;
   - for a numeric request (how much, how tight, how long, how far, how many, what torque, the
     spec, set to: the triggers below), a
     clause of the span holds a value and unit, or an authored count, of the asked kind, and
     that clause names every requested part and modifier. A socket size is a size, not a length; a part word counts only
     when it is not the modifier of another, unrequested part ("caliper" in "caliper bracket
     bolts" is not the caliper; "bracket" in "bracket bolts" is, since bolts and nuts carry their
     part's value), so another part's torque never binds.
   A number for a bare fastener ("the bolts", "the nuts", nothing that says which) is refused,
   and a picked chunk that gives the asked fastener two values the question does not choose
   between is `ambiguous_job`, never ok.
   A pick without such a span is `context_mismatch`.
   Four structural backstops sit under the lexical rules:
   - **A hazard never answers a numeric request.** A hazard's numbers ("let old filters drain
     for twelve hours") are never a spec, capacity, torque or duration; a numeric request binds
     step, task and background chunks only.
   - **"go", "goes", "pour" and "dump" are disposal words only with a disposal cue**: a waste
     word said in the question (old, used, waste, recycle, dump, trash) or "dispose". The
     answering span marks its item as waste too ("Pour used oil into the labelled used-oil
     tank"). Without a cue the question asks about a fill or a level, "where … go" included:
     "go to" and "goes to" ask for a value ("what does the drain plug go to", "what does the
     coolant level go to"), "where does the new coolant go" binds the refill step that says pour
     beside coolant, and a hazard is never the pick.
   - **A job's duration sits in its overview, and nowhere else.** A request that names the job
     ("how long does the oil change take", "what does the oil change take") binds a duration in
     a task chunk only, and the overview's duration binds only such a request: "how long should
     the oil drain" never gets the whole job's thirty minutes, nor does a request that names the
     job but also says what it times ("how long do i let the old filter drain after the oil
     change"), which asks for one step's duration, or names a part apart from the job phrase
     or a waste word ("how long for the old filter on the oil change"), or says a second job
     word ("how long to change the filter in the oil change"). The one job phrase must name the
     picked document's job, and "time" asks for a duration as "how long" does. A step's
     duration binds only in a clause that says what the question times ("run", "drain"); a bare
     spec question that names no job binds no duration at all. For this the clause splitter
     keeps an "and" that joins two vocabulary nouns ("an engine oil and filter change") inside
     one clause, and so does the job phrase.
   - **A hazard is quoted for a safety question.** A question that asks for no number and names
     no operation quotes a hazard only when it says a safety word or uses a permission form (the
     `!` and `?` lines of `prompts/gates-v1.txt`: "is it safe to open the radiator cap hot", "can
     i work under the car on just the jack"), and a disposal hazard only when it also names
     waste. "what is the old filter" and "where do i put the new oil" quote no hazard.
   A question that names a job ("change the battery", "walk me through…") and asks for no number
   binds only the job's own document, whose title names every requested part. A vocabulary word
   used as a verb ("lower the lift", "oil the gasket") names no part, and loosening asks for no
   torque.
4. Hazard picks are quoted word for word and skip step 5, as in Patrick's pipeline; a request
   for the job's steps (the pipeline's whole-job trigger) never binds a hazard, which is quoted
   alone.
5. Any other non-hazard document whose span qualifies in the same context competes: by vehicle, by
   side or by job. A document written for the same job on another vehicle or side (its title is
   the same once side words are removed) is bound only on the requested words it uses at all, so a
   job written differently there still competes. Competitors make the pick `ambiguous_job`, with
   one candidate per document, each represented by a chunk that carries its qualifying span.
   `all vehicles` documents compete as jobs, never as a vehicle choice.
6. Patrick's veto. Until Travis and Patrick review the cases listed under "Proposed" in
   `docs/results/gate-flips.md`, a pick these rules would answer but Patrick's gates refuse stays
   refused, with his reason and no candidates. So the rebuilt gates may refuse more than his,
   never less. `PATRICK_VETO` turns it off once the review approves the list.
"""

import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from app import checks, jev, retrieve
from app.paths import resource_path

SIDES = frozenset({"front", "rear", "left", "right"})
# Words that name a kind of vehicle, never one vehicle. "car" and "truck" are body words too.
GENERIC_VEHICLES = frozenset(
    {"sedan", "pickup", "truck", "van", "suv", "car", "all", "vehicles"}
)
# Patrick's full explicit vehicle pattern: an unknown vehicle fails closed.
VEHICLE_PATTERN = re.compile(r"\b([a-z]+\s+(?:sedan|pickup|truck|van|suv))\b")
# Request words that are never modifiers: whole-job requests and general adjectives.
WHOLE_JOB = frozenset(
    "walk through start finish end step steps procedure replace replacement change install "
    "installation job please explain all entire full complete".split()
)
PLAIN = frozenset({"new", "old"})
# The pipeline's own whole-job trigger: such a request is answered with the job's steps.
WHOLE_JOB_REQUEST = re.compile(
    r"walk\s+me\s+through|from\s+start|steps|procedure|how\b.*\b(?:replace|change|install)\b",
    re.I,
)
FASTENERS = frozenset({"bolt", "nut"})
ATTRIBUTE_SKIP = frozenset({"kind", "type", "sort"})
# Words that mark a thing as waste. A disposal request says one of these, or "where ... go", and so
# does the span that answers it ("Pour used oil into the labelled used-oil tank").
WASTE_WORDS = frozenset(
    "old used waste wastes recycle recycles recycled recycling trash dump dumps dumped dumping "
    "throw throws threw thrown".split()
)
# A disposal cue is a waste word said in the question itself, or "dispose". "where ... go" alone is
# not one: "where does the new oil go" asks where to fill.
DISPOSAL_CUES = WASTE_WORDS | frozenset(
    "dispose disposes disposed disposing disposal".split()
)
# The operation group in the vocabulary that lists this word is the disposal group; the one that
# lists "loosen" is the loosening group, which asks for no torque.
DISPOSAL_MARK = "disposal"
LOOSEN_MARK = "loosen"
# Words that name a job rather than one of its steps ("change the battery", "the oil change", "the
# brake fluid flush"). Past participles are left out: "why is the crush washer replaced" names a
# part, not the job; and "drain" names a step.
JOB_WORDS = frozenset(
    "change changes changing replace replaces replacing replacement install installs installing "
    "installation swap swaps swapping service flush flushes flushing job".split()
)
# A vocabulary word followed by one of these is a verb, not a part: "lower the lift", "hold the
# caliper", "plug the memory saver in", "oil the gasket".
DETERMINERS = frozenset(
    "the a an it its them this that these those my your our their".split()
)
# Words that place a duration against the job rather than name what it times: "before" in "how
# long should the car cool before an oil change". They are anchors on purpose, so a question that
# says one is never the job's own duration; but a step's clause saying "before" ("before going
# underneath") does not thereby time what the question asked, so they never bind a clause alone.
TIMING_WORDS = frozenset("after before during while until".split())

# Numeric requests: single words and two-word phrases, each naming the quantity kinds it asks for.
KIND_WORDS = {
    "torque": "torque",
    "torqued": "torque",
    "tighten": "torque",
    "tightened": "torque",
    "ft": "torque",
    "lb": "torque",
    "capacity": "volume",
    "quart": "volume",
    "litre": "volume",
    "liter": "volume",
    "gallon": "volume",
    "thickness": "length",
    "thick": "length",
    "thin": "length",
    "diameter": "length",
    "minimum": "length",
    "maximum": "length",
    "width": "length",
    "wide": "length",
    "newton": "torque",
    "nm": "torque",
    "minute": "time",
    "hour": "time",
    "inch": "distance",
    "voltage": "voltage",
    "volt": "voltage",
    "weigh": "weight",
    "weight": "weight",
    "ton": "weight",
    "temperature": "temperature",
    "degree": "temperature",
    "interval": "interval",
    "mile": "interval",
    "size": "size",
}
KIND_PHRASES = {
    ("how", "much"): {"volume", "weight", "length"},
    ("how", "many"): {"count"},
    ("how", "long"): {"time"},
    ("how", "far"): {"distance", "length"},
    ("how", "tight"): {"torque"},
    ("how", "hot"): {"temperature"},
    ("how", "heavy"): {"weight"},
    ("how", "high"): {"distance"},
    ("how", "thick"): {"length"},
    ("how", "thin"): {"length"},
    ("how", "often"): {"interval"},
    ("what", "torque"): {"torque"},
    ("what", "size"): {"size"},
    ("foot", "pound"): {"torque"},
}
# Units said after "how many", one or two words, and the kind each names.
UNIT_KINDS = {
    ("foot", "pounds"): "torque",
    ("foot", "pound"): "torque",
    ("ft", "lb"): "torque",
    ("ft", "lbs"): "torque",
    ("newton", "meters"): "torque",
    ("newton", "metres"): "torque",
    ("nm",): "torque",
    **{
        (u,): "volume"
        for u in "quart quarts litre litres liter liters gallon gallons".split()
    },
    **{(u,): "length" for u in "mm millimeters millimetres".split()},
    **{(u,): "time" for u in "minute minutes hour hours second seconds".split()},
    **{(u,): "voltage" for u in "volt volts".split()},
    **{(u,): "weight" for u in "pound pounds lbs ton tons".split()},
    **{(u,): "distance" for u in "inch inches".split()},
    **{(u,): "temperature" for u in "degree degrees".split()},
    **{(u,): "interval" for u in "mile miles".split()},
}
# Words and phrases that ask for a specification without naming its kind: any measured value
# binds (a socket size does not; a size is asked for by name).
SPECIFIED = frozenset(
    {
        "torque",
        "volume",
        "length",
        "time",
        "distance",
        "voltage",
        "weight",
        "temperature",
        "interval",
    }
)
SPEC_WORDS = frozenset(
    "spec specs specification specifications setting settings value values rating rated "
    "take takes number numbers".split()
)
SPEC_PHRASES = frozenset({("set", "to"), ("torqued", "to"), ("be", "at")})
# "go to" and "goes to" ask for a value only in the fill or level sense: "what does the drain plug
# go to", not "where does the old oil go to".
FILL_PHRASES = frozenset({("go", "to"), ("goes", "to")})
TRIGGERS = (
    frozenset(KIND_WORDS)
    | SPEC_WORDS
    | {w for pair in KIND_PHRASES for w in pair} - {"how", "what"}
    | {"set", "time"}
)

NUMBER_WORD = (
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
    r"hundred|half|quarter|quarters|dozen"
)
COUNT = rf"(?:\d+(?:[.,]\d+)*|(?:{NUMBER_WORD})(?:[- ](?:{NUMBER_WORD}))*)"
UNITS = {
    "torque": r"ft-lb|foot-pounds?|lb-ft|nm",
    "volume": r"quarts?|litres?|liters?|gallons?",
    "mm": r"mm|millimet(?:re|er)s?",
    "voltage": r"volts?",
    "time": r"minutes?|hours?|seconds?",
    "weight": r"pounds?|lbs?|tons?",
    "distance": r"inch(?:es)?|feet",
    "temperature": r"degrees?",
    "interval": r"miles?|years?|months?",
    "count": r"clicks?|times|turns?",
}
MEASURED = re.compile(
    rf"\b(?P<num>{COUNT}|an?)(?:\s+|-)(?P<unit>{'|'.join(f'(?P<{k}>{v})' for k, v in UNITS.items())})\b"
)
COUNTED = re.compile(rf"\b(?P<num>{COUNT})\s+(?:\d+\s*mm\s+)?(?P<unit>[a-z][a-z-]*)")
# A millimetre value is a measurement only when its clause says what is measured; else it is a size.
LENGTH_CUES = frozenset(
    "thickness thick thin diameter minimum maximum less left measure wear worn deep depth wide".split()
)
CLAUSE = re.compile(r",\s*|;\s*|\s+(?:and|then|or)\s+(?=[a-z])")
WORD = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Vocab:
    words: frozenset
    plurals: dict
    text: str
    operations: tuple = ()  # frozensets of raw words, one per operation
    safety: frozenset = (
        frozenset()
    )  # raw words that ask about a hazard ("safe", "gloves")
    permissions: tuple = ()  # raw word sequences that ask permission ("can", "i")


def parse_vocab(text: str) -> Vocab:
    words, plurals, operations, safety, permissions = set(), {}, [], set(), []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("="):
            group = frozenset(line[1:].split())
            if not group:
                raise ValueError("gate vocabulary has an empty operation line")
            operations.append(group)
            continue
        if line.startswith("!"):
            safety |= set(line[1:].split())
            continue
        if line.startswith("?"):
            form = tuple(line[1:].split())
            if not form:
                raise ValueError("gate vocabulary has an empty permission line")
            permissions.append(form)
            continue
        parts = line.split()
        if len(parts) == 1:
            words.add(parts[0])
        elif len(parts) == 2:
            plurals[parts[0]] = parts[1]
        else:
            raise ValueError(
                f"gate vocabulary line is neither a word nor a plural pair: {line!r}"
            )
    if not set(plurals.values()) <= words:
        raise ValueError("gate vocabulary folds a plural to a word it does not list")
    return Vocab(
        frozenset(words),
        plurals,
        text,
        tuple(operations),
        frozenset(safety),
        tuple(permissions),
    )


def load_vocab(path: Path | None = None) -> Vocab:
    path = resource_path("prompts/gates-v1.txt") if path is None else path
    return parse_vocab(Path(path).read_text())


VOCAB = load_vocab()


def fold(word: str, vocab: Vocab | None = None) -> str:
    """A plural folded to its singular: the vocabulary's corpus plurals first, then a plain -s."""
    vocab = VOCAB if vocab is None else vocab
    if word in vocab.plurals:
        return vocab.plurals[word]
    if (
        word not in vocab.words
        and len(word) > 3
        and word.endswith("s")
        and not word.endswith(("ss", "us", "is"))
    ):
        return word[:-1]
    return word


def words(text: str, vocab: Vocab | None = None) -> set[str]:
    """`retrieve.terms` with plurals folded, as a set."""
    return {fold(t, vocab) for t in retrieve.terms(text)}


def _tokens(text: str, vocab: Vocab) -> list[str | None]:
    """The question's words in order, folded, with None where a stopword breaks a phrase."""
    out = []
    for raw in re.findall(r"[a-z0-9]+", text.lower()):
        if raw in retrieve.STOPWORDS:
            out.append(None)
            continue
        word = fold(raw, vocab)
        for alias in retrieve.ALIASES.get(raw, ()):
            if word not in vocab.words and fold(alias, vocab) in vocab.words:
                word = fold(alias, vocab)
        out.append(word)
    return out


def spans(body: str) -> list[str]:
    """The evidence spans of a chunk body: its sentences. The heading is never a span."""
    return checks.sentences(body)


@dataclass(frozen=True)
class Quantity:
    kind: str
    value: str
    unit: str
    clause: str


def clause_spans(text: str, vocab: Vocab | None = None) -> list[tuple[int, int]]:
    """(start, end) of each clause of a sentence.

    Cut at commas and semicolons, and at "and", "then" or "or" between two words, except an "and"
    or "or" that joins two vocabulary nouns into one phrase ("an engine oil and filter change",
    "coolant or brake fluid"): that conjunction is inside a noun phrase, so both nouns stay in the
    clause with the value. "ft-lb and the hold-down nuts" still cuts, since "lb" is no noun.
    """
    vocab = VOCAB if vocab is None else vocab
    lower = text.lower()
    bounds, start = [], 0
    for m in CLAUSE.finditer(lower):
        if m.group().strip() in ("and", "or"):
            before = WORD.findall(lower[start : m.start()])
            after = WORD.match(lower, m.end())
            if (
                before
                and after
                and fold(before[-1], vocab) in vocab.words
                and fold(after.group(), vocab) in vocab.words
            ):
                continue
        bounds.append((start, m.start()))
        start = m.end()
    bounds.append((start, len(text)))
    return bounds


def clauses(text: str, vocab: Vocab | None = None) -> list[str]:
    return [text[a:b] for a, b in clause_spans(text, vocab)]


def quantities(span: str) -> list[Quantity]:
    """Every value with a unit, or authored count, in a span, with the clause that holds it."""
    found = []
    for clause in clauses(span.lower()):
        cue = bool(set(re.findall(r"[a-z]+", clause)) & LENGTH_CUES)
        taken = []
        for m in MEASURED.finditer(clause):
            kind = next(k for k in UNITS if m.group(k))
            if m.group("num") in ("a", "an") and kind not in ("time", "count"):
                continue
            if kind == "mm":
                kind = "length" if cue else "size"
            found.append(Quantity(kind, m.group("num"), m.group("unit"), clause))
            taken.append(m.span("num"))
        for m in COUNTED.finditer(clause):
            noun = m.group("unit")
            if (
                any(a <= m.start("num") < b for a, b in taken)
                or noun in retrieve.STOPWORDS
            ):
                continue
            if re.fullmatch("|".join(UNITS.values()), noun):
                continue
            found.append(Quantity("count", m.group("num"), noun, clause))
    return found


@dataclass(frozen=True)
class Request:
    parts: frozenset
    sides: frozenset
    literal: frozenset  # modifiers and the "what X" word: must be in the span itself
    kinds: frozenset
    named: frozenset  # vehicles said in the question, lower case
    # Raw words of every operation the question says.
    operations: frozenset = frozenset()
    # A "why" question: answered by background or a hazard, never a step.
    why: bool = False
    # The pipeline's whole-job trigger: a hazard alone does not answer it.
    whole_job: bool = False
    # A disposal word with a disposal cue: the answering span marks its item as waste.
    disposal: bool = False
    # A disposal word without a cue: a fill or level, never answered by a hazard.
    fill: bool = False
    # Named no quantity kind; made numeric by a spec word or "go to".
    widened: bool = False
    # Names the job ("the oil change", "replace the battery"): its duration is in the overview.
    job: bool = False
    # Asks about safety: a safety word or a permission form. A hazard is quoted for such a question.
    safety: bool = False
    # Says a waste word (old, used, waste): a disposal hazard is quoted only then.
    waste: bool = False
    # The words that say what a duration question times ("drain", "run"); a step's duration
    # binds only in a clause that holds one of them.
    anchors: frozenset = frozenset()
    # Every part word is said inside the job phrase ("the brake fluid flush", "change the oil"),
    # none apart from it ("the old filter on the oil change").
    job_scoped: bool = False
    # How many job words the question says ("change the filter in the oil change" says two).
    job_words: int = 0
    # The part words of the job phrase, which must name the picked document's job.
    job_parts: frozenset = frozenset()


def _vehicle_names(chunks):
    return {
        name: vehicle.lower()
        for vehicle in {c["vehicle"] for c in chunks}
        for name in vehicle.lower().split()
        if name not in GENERIC_VEHICLES
    }


def part_vocabulary(vocab: Vocab, chunks) -> frozenset:
    return vocab.words - SIDES - GENERIC_VEHICLES - set(_vehicle_names(chunks))


def request(text: str, chunks, vocab: Vocab) -> Request:
    names = _vehicle_names(chunks)
    parts_vocab = part_vocabulary(vocab, chunks)
    tokens = _tokens(text, vocab)
    present = words(text, vocab)
    raw = WORD.findall(text.lower())
    # A vocabulary word used as a verb ("lower the lift", "oil the gasket") names no part, unless
    # the question also uses it as a noun.
    verbs = {
        t
        for i, t in enumerate(tokens)
        if t is not None and i + 1 < len(raw) and raw[i + 1] in DETERMINERS
    }
    nouns = {
        t
        for i, t in enumerate(tokens)
        if t is not None and (i + 1 == len(raw) or raw[i + 1] not in DETERMINERS)
    }
    parts = frozenset((present & parts_vocab) - (verbs - nouns))
    excluded = SIDES | GENERIC_VEHICLES | set(names) | TRIGGERS | WHOLE_JOB | PLAIN
    literal = set()
    for i, token in enumerate(tokens):
        if token not in parts:
            continue
        j = i - 1
        while j >= 0 and tokens[j] is not None:
            if tokens[j] not in parts and tokens[j] not in excluded:
                literal.add(tokens[j])
            j -= 1
    for i, word in enumerate(raw[:-1]):
        nxt = tokens[i + 1]
        if (
            word in ("what", "which")
            and nxt is not None
            and nxt not in parts_vocab | excluded | ATTRIBUTE_SKIP
        ):
            literal.add(nxt)
    kinds = {KIND_WORDS[w] for w in present if w in KIND_WORDS}
    # "time for the old filter" asks for a duration as "how long" does. The raw word only:
    # "how many times" is a count.
    if "time" in raw:
        kinds.add("time")
    for a, b in zip(raw, raw[1:]):
        kinds |= KIND_PHRASES.get((a, fold(b, vocab)), set())
    # "how many foot pounds", "how many quarts": the unit names the kind; it is not a count.
    for i in range(len(raw) - 2):
        if (raw[i], raw[i + 1]) == ("how", "many"):
            unit = UNIT_KINDS.get(tuple(raw[i + 2 : i + 4])) or UNIT_KINDS.get(
                (raw[i + 2],)
            )
            if unit:
                kinds = (kinds - {"count"}) | {unit}
    said = set(raw)
    groups = [g for g in vocab.operations if g & said]
    operations = frozenset().union(*groups) if groups else frozenset()
    # "go", "goes" and "pour" are disposal words only with a disposal cue ("where does the old oil
    # go"). Said without one they are fill or level words: the question is numeric when it asks
    # for a value, and a hazard never answers it.
    disposal_group = next(
        (g for g in vocab.operations if DISPOSAL_MARK in g), frozenset()
    )
    cued = bool(said & DISPOSAL_CUES)
    disposal = disposal_group in groups and cued
    fill = disposal_group in groups and not cued
    # A hazard is quoted for a question that asks about safety ("is it safe", "can i", "gloves"),
    # and a disposal hazard for one that names waste.
    safety = bool(said & vocab.safety) or any(
        tuple(raw[i : i + len(form)]) == form
        for form in vocab.permissions
        for i in range(len(raw) - len(form) + 1)
    )
    # The operations that keep a weak value word plain: "what do i take the filter off with" asks
    # how, not how much. Fill words are not among them.
    blocking = operations - disposal_group if fill else operations
    spec = present & SPEC_WORDS
    if {"off", "out"} & said:
        spec -= {"take", "takes"}
    # When in doubt a request is numeric. A spec word (spec, setting, value, rating, number) or
    # "set to" asks for a number whatever else the question says, and so does "go to" in the fill
    # sense. "take" and "what are the <part>" are weaker: they count only when the question
    # names no operation. None of these widens a request that already names its kind.
    widened = False
    if not kinds:
        pairs = set(zip(raw, raw[1:]))
        doubt = bool(spec - {"take", "takes"}) or bool(pairs & SPEC_PHRASES)
        doubt |= fill and bool(pairs & FILL_PHRASES)
        if not blocking:
            doubt |= bool(spec)
            for i in range(len(raw) - 1):
                if raw[i] == "what" and raw[i + 1] in ("are", "is", "s"):
                    # "what is the <part>", with any side, modifier or "new"/"old" before the
                    # part: "what is the old filter" asks for a value like "what is the plug".
                    rest = [
                        t
                        for t in tokens[i + 2 :]
                        if t is not None
                        and t not in SIDES
                        and t not in literal
                        and t not in PLAIN
                    ]
                    doubt |= bool(rest) and rest[0] in parts
        if doubt:
            kinds = set(SPECIFIED)
            widened = True
    # Loosening has no torque: "how tight do i loosen the lug nuts" asks how, "what's the loosen
    # spec" asks for a number the corpus does not hold.
    loosen_group = next((g for g in vocab.operations if LOOSEN_MARK in g), frozenset())
    if loosen_group & said:
        kinds -= {"torque"}
    job = bool(said & JOB_WORDS)
    # What a duration question times, beyond the part: "drain" in "how long do i let the oil
    # drain". A step's duration binds only in a clause that says one of these.
    anchors = frozenset(
        t
        for t in tokens
        if t is not None
        and t not in parts
        and t not in literal
        and t not in excluded
        and t not in JOB_WORDS
        and t not in vocab.safety
    )
    # The job phrase, for a question that says one job word: the noun run before it ("the brake
    # fluid flush", "the engine oil and filter change") or, when nothing names the job there (the
    # job word is a verb), the run after it past any determiner ("change the oil filter"). An
    # "and" or "or" between two vocabulary nouns stays inside the run, as in the clause splitter.
    # A part said anywhere else ("how long for the old filter on the oil change", "how long does
    # the oil change filter take") is asked about in its own right, so the question is not the
    # job's duration; nor is a question with a second job word ("how long to change the filter
    # in the oil change"), which asks about a step of the job.
    def noun(i):
        return 0 <= i < len(raw) and tokens[i] in vocab.words

    def run(i, step):
        found = []
        while 0 <= i < len(raw):
            if tokens[i] is not None and raw[i] not in JOB_WORDS:
                found.append(i)
            elif raw[i] in ("and", "or") and noun(i - 1) and noun(i + 1):
                pass
            else:
                break
            i += step
        return found

    job_at = [i for i, word in enumerate(raw) if word in JOB_WORDS]
    in_job = []
    if len(job_at) == 1:
        (i,) = job_at
        in_job = run(i - 1, -1)
        if not any(tokens[j] in parts for j in in_job):
            k = i + 1
            while k < len(raw) and raw[k] in DETERMINERS:
                k += 1
            in_job = run(k, 1)
    job_scoped = all(i in in_job for i, t in enumerate(tokens) if t in parts)
    job_parts = frozenset(tokens[i] for i in in_job if tokens[i] in parts)
    named = {
        v
        for v in VEHICLE_PATTERN.findall(text.lower())
        if v.split()[0] not in retrieve.STOPWORDS
    }
    named |= {names[w] for w in present if w in names}
    return Request(
        parts,
        frozenset(present & SIDES),
        frozenset(literal),
        frozenset(kinds),
        frozenset(named),
        operations,
        bool(raw) and raw[0] == "why",
        bool(WHOLE_JOB_REQUEST.search(text)),
        disposal,
        fill,
        widened,
        job,
        safety,
        bool(said & WASTE_WORDS),
        anchors,
        job_scoped=job_scoped,
        job_words=len(job_at),
        job_parts=job_parts,
    )


def part_words(text: str, vocab: Vocab, chunks) -> set[str]:
    """The vocabulary parts the question names, for the answer's number-binding check."""
    return set(request(text, chunks, vocab).parts)


def vehicle_conflict(text: str, chunks, vehicle: str | None) -> bool:
    """True when the question says a vehicle that is not the chip. Needs no pick or shortlist."""
    if vehicle is None:
        return False
    return any(n != vehicle.lower() for n in request(text, chunks, VOCAB).named)


def _fits(chunk, names) -> bool:
    vehicle = chunk["vehicle"].lower()
    return vehicle == "all vehicles" or all(n == vehicle for n in names)


def _counted(clause: str, parts, parts_vocab, vocab) -> set[str]:
    """Requested part words in a clause that are not modifiers of another, unrequested part.

    A part's own fasteners carry its value: "bracket" counts in "bracket bolts", but "caliper"
    does not count in "caliper bracket bolts". A requested fastener does not count when an
    unrequested part names it: "bolts" in "slide pin bolts" are not the bracket bolts, and "nuts"
    in "terminal nuts" are not the hold-down nuts.
    """
    tokens = [fold(t, vocab) for t in re.findall(r"[a-z0-9]+", clause)]
    return {
        t
        for i, t in enumerate(tokens)
        if t in parts
        and (
            i + 1 == len(tokens)
            or tokens[i + 1] not in parts_vocab
            or tokens[i + 1] in parts
            or tokens[i + 1] in FASTENERS
        )
        and not (t in FASTENERS and _named_by_other(tokens, i, parts, parts_vocab))
    }


def _named_by_other(tokens, i, parts, parts_vocab) -> bool:
    """Is the fastener at `i` named by an unrequested part said before it ("the terminal nuts",
    "the hold-down nuts", "the lower bolt")? Walks back to the first stopword."""
    j = i - 1
    while j >= 0 and tokens[j] not in retrieve.STOPWORDS:
        if tokens[j] in parts_vocab and tokens[j] not in parts:
            return True
        j -= 1
    return False


def _sides(span: str, parts, vocab) -> set[str]:
    """The sides a span gives the requested parts: "front" in "the front caliper", not in "chock
    the front wheels" when the wheels were not asked about."""
    tokens = [fold(t, vocab) for t in re.findall(r"[a-z0-9]+", span.lower())]
    return {
        t for i, t in enumerate(tokens[:-1]) if t in SIDES and tokens[i + 1] in parts
    }


def _disposal_hazard(chunk, vocab: Vocab) -> bool:
    """Does a sentence of this hazard say where waste goes ("Pour used oil into the tank")?"""
    group = next((g for g in vocab.operations if DISPOSAL_MARK in g), frozenset())
    for span in spans(chunk["body"]):
        raw = set(WORD.findall(span.lower()))
        if raw & group and raw & WASTE_WORDS:
            return True
    return False


def _hazard_blocked(chunk, req: Request, vocab: Vocab) -> bool:
    """When a hazard pick is refused before its span is read.

    A hazard's numbers ("let old filters drain for twelve hours") are never a spec, capacity, torque
    or duration, and without a disposal cue its "pour" or "go" is not the asked fill: such a request
    binds step, task and background chunks only. A question that names an operation reaches a
    hazard only through a span that says the operation beside the part (step 3). Any other question
    quotes a hazard only when it asks about safety (a safety word or a permission form from the
    vocabulary), and a disposal hazard only when it also names waste: "what is the old filter" and
    "where do i put the new oil" quote no hazard.
    """
    if chunk["type"] != "hazard":
        return False
    if req.kinds or req.fill:
        return True
    if req.operations:
        return False
    if not req.safety:
        return True
    return _disposal_hazard(chunk, vocab) and not req.waste


def _asks_job_duration(req: Request, title: set) -> bool:
    """Does the question ask how long the job of the document titled `title` takes?

    Only when it says one job phrase, that phrase names this document's job (its parts are all
    title words), and, with the phrase removed, nothing else in the question is a part, another
    job word, a word that says what it times or a waste word: "how long does the oil change
    take". "how long do i let the old filter drain after the oil change" times one step; "how
    long for the old filter on the oil change" and "how long to change the filter in the oil
    change" ask about a part or a step of the job. For them the overview's whole-job duration is
    not the answer.
    """
    return (
        req.job_words == 1
        and req.job_scoped
        and bool(req.job_parts)
        and req.job_parts <= title
        and not req.anchors
        and not req.waste
    )


def _times_the_question(req: Request, clause: set, title: set) -> bool:
    """Does this duration time what the question asked about?

    A job-duration question is answered by the job's own duration (`_kinds_for` has already
    limited that to the overview). Any other duration question names what it times ("run",
    "drain"), and the clause must say that word, or the value belongs to some other step. A
    timing word alone ("before", "during") is not what the question times.
    """
    return _asks_job_duration(req, title) or bool((req.anchors - TIMING_WORDS) & clause)


def duration_binds(req: Request, clause: set, title: set) -> bool:
    """For the answer verifier: may a duration in a source clause with these words, in the
    document titled with the words `title`, answer `req`?

    The gates' rule, without a pick: a question that asks for no duration is not limited here
    (its other numbers bind as usual); a bare spec question that is not the job's duration binds
    none; any other duration question binds as `_times_the_question` says.
    """
    if "time" not in req.kinds:
        return True
    if req.widened and not _asks_job_duration(req, title):
        return False
    return _times_the_question(req, clause, title)


def _kinds_for(req: Request, chunk) -> frozenset:
    """The quantity kinds this chunk may answer.

    A duration is evidence when the question asks for one ("how long") or names the job ("what
    does the oil change take"), never for a bare spec question. A job's duration sits in its
    overview and nowhere else, both ways: a step's "two to three minutes" never answers "how long
    does the oil change take", and the overview's "thirty minutes" never answers "how long should
    the oil drain", nor "how long should the oil drain during an oil change", which names the job
    but times one step.
    """
    kinds = set(req.kinds)
    if "time" in kinds:
        job = _asks_job_duration(req, words(chunk["title"]))
        if req.widened and not job:
            kinds.discard("time")
        elif job != (chunk["type"] == "task"):
            kinds.discard("time")
    return frozenset(kinds)


def _qualifies(
    chunk, req: Request, parts, literal, parts_vocab, vocab, scoped=False
) -> bool:
    """Does one body sentence of the chunk bind the request?

    `scoped` lets a same-job document on another vehicle or side compete on its title alone for
    the operation's part, since it may write the job differently.
    """
    title = words(chunk["title"], vocab)
    if req.why and chunk["type"] not in ("train", "hazard"):
        return False
    kinds = _kinds_for(req, chunk)
    if req.kinds and not kinds:
        return False
    if not (parts | req.sides) <= words(jev.passage_text(chunk), vocab):
        return False
    # A question that names a job and asks for no number is answered by the job's own document.
    if (req.job or req.whole_job) and not req.kinds and not parts <= title:
        return False
    for span in spans(chunk["body"]):
        held = words(span, vocab)
        if req.operations and not req.kinds:
            # The operation binds beside a part the span itself says.
            raw_span = set(WORD.findall(span.lower()))
            if not req.operations & raw_span:
                continue
            # A hazard is quoted word for word, so it must carry every operation the question
            # says, not one of them: "the parking brake is off" does not answer "can i blow the
            # brake dust off". A step may still answer an operation it writes over two sentences.
            if chunk["type"] == "hazard" and not all(
                group & raw_span for group in vocab.operations if group & req.operations
            ):
                continue
            # A disposal span marks its item as waste: "Pour used oil into the used-oil tank".
            if req.disposal and not raw_span & WASTE_WORDS:
                continue
            # In a quoted hazard the part must be the sentence's own, not the modifier of another:
            # "Never put it in the used-oil tank" is about brake fluid, not where used oil goes.
            if chunk["type"] == "hazard" and not (
                parts & _counted(span.lower(), parts, parts_vocab, vocab)
            ):
                continue
            if not (parts & held or scoped):
                continue
        # A number binds only to parts its own sentence names; the title scopes words, not values.
        scope = held if req.kinds else held | title
        if not literal <= held or not parts <= scope:
            continue
        if req.sides and not req.sides <= (
            _sides(span, parts, vocab) or (title & SIDES)
        ):
            continue
        if req.kinds:
            # The value's own clause names every requested part and modifier. A step's duration
            # also says what the question times ("drain", "run"), or it is some other step's.
            if any(
                q.kind in kinds
                and parts <= _counted(q.clause, parts, parts_vocab, vocab)
                and literal <= words(q.clause, vocab)
                and (
                    q.kind != "time"
                    or _times_the_question(req, words(q.clause, vocab), title)
                )
                for q in quantities(span)
            ):
                return True
        elif parts & held or parts <= title:
            return True
    return False


def _job(title: str, vocab) -> frozenset:
    return frozenset(words(title, vocab) - SIDES)


def _candidate(chunk) -> dict:
    return {
        "doc": chunk["doc"],
        "title": chunk["title"],
        "vehicle": chunk["vehicle"],
        "section": chunk["section"],
        "chunk_id": chunk["id"],
    }


@dataclass
class GateResult:
    ok: bool
    reason: Literal["ok", "context_mismatch", "ambiguous_job"]
    candidates: list[dict] = field(default_factory=list)


def _rule(text, chunk, chunks, vocab, vehicle) -> GateResult:
    """Steps 1 to 5 of the module docstring."""
    refused = GateResult(False, "context_mismatch", [])
    req = request(text, chunks, vocab)
    if vehicle is not None and any(n != vehicle.lower() for n in req.named):
        return refused
    names = req.named | ({vehicle.lower()} if vehicle else set())
    parts_vocab = part_vocabulary(vocab, chunks)
    if not _fits(chunk, names) or not req.parts:
        return refused
    # A number for "the bolts" or "the nuts" alone: the question does not say which.
    if req.kinds and req.parts <= FASTENERS and not req.literal:
        return refused
    if _hazard_blocked(chunk, req, vocab):
        return refused
    if not _qualifies(chunk, req, req.parts, req.literal, parts_vocab, vocab):
        return refused
    if chunk["type"] == "hazard":
        # A hazard pick is quoted alone, before the whole-job path, so it never answers a request
        # for the job's steps.
        return refused if req.whole_job else GateResult(True, "ok", [])
    job = _job(chunk["title"], vocab)
    docs: dict[str, list[dict]] = {}
    for c in chunks:
        if c["doc"] != chunk["doc"]:
            docs.setdefault(c["doc"], []).append(c)
    candidates = [_candidate(chunk)]
    for doc_chunks in docs.values():
        if not _fits(doc_chunks[0], names):
            continue
        parts, literal = req.parts, req.literal
        scoped = _job(doc_chunks[0]["title"], vocab) == job
        doc_req = req
        if scoped:
            used = set().union(*(words(jev.passage_text(c), vocab) for c in doc_chunks))
            parts, literal = parts & used, literal & used
            if not parts:
                continue
            said = set(
                re.findall(
                    r"[a-z0-9]+",
                    " ".join(
                        c["body"].lower() for c in doc_chunks if c["type"] != "hazard"
                    ),
                )
            )
            if not req.operations & said:
                doc_req = replace(req, operations=frozenset())
        rep = next(
            (
                c
                for c in doc_chunks
                if c["type"] != "hazard"
                and _qualifies(c, doc_req, parts, literal, parts_vocab, vocab, scoped)
            ),
            None,
        )
        if rep is not None:
            candidates.append(_candidate(rep))
    if len(candidates) > 1:
        return GateResult(False, "ambiguous_job", candidates)
    if _values_inside(chunk, req, parts_vocab, vocab) > 1:
        return GateResult(False, "ambiguous_job", [])
    return GateResult(True, "ok", [])


def _values_inside(chunk, req: Request, parts_vocab, vocab) -> int:
    """How many different values of the asked kind the picked chunk gives the asked fastener.

    A backstop for one chunk that holds two values for one fastener noun ("the terminal nuts to
    4 ft-lb and the hold-down nuts to 6 ft-lb"): unless the question's other parts and modifiers
    select exactly one clause, the pick is ambiguous, never ok. 0 or 1 when nothing is in doubt.
    """
    fasteners = req.parts & FASTENERS
    if not req.kinds or not fasteners:
        return 0
    loose, strict = set(), set()
    for span in spans(chunk["body"]):
        for q in quantities(span):
            if q.kind not in req.kinds or not fasteners & words(q.clause, vocab):
                continue
            loose.add((q.value, q.unit))
            if req.parts <= _counted(
                q.clause, req.parts, parts_vocab, vocab
            ) and req.literal <= words(q.clause, vocab):
                strict.add((q.value, q.unit))
    selector = (req.parts - FASTENERS) or req.literal
    if len(loose) > 1 and (not selector or len(strict) != 1):
        return len(loose)
    return len(strict)


# Patrick's gates as they stood at 1804fef, kept only as the veto of step 6. The frozen copy in
# tests/fixtures/gates_baseline.py is the measuring instrument; tests/test_gates.py checks that
# the two agree on every replay case.
PATRICK_VETO = True
_PATRICK_PARTS = frozenset(
    "brake oil battery filter pad pads piston caliper rotor lug plug terminal bracket".split()
)


def _patrick_context(text, chunk, chunks) -> bool:
    asked = set(retrieve.terms(text))
    if not asked & (_PATRICK_PARTS | SIDES) <= set(
        retrieve.terms(jev.passage_text(chunk))
    ):
        return False
    vehicle = chunk["vehicle"].lower()
    generic = vehicle == "all vehicles"
    named = [
        v
        for v in VEHICLE_PATTERN.findall(text.lower())
        if v.split()[0] not in retrieve.STOPWORDS
    ]
    if not generic and named and any(v != vehicle for v in named):
        return False
    return generic or not any(
        name not in {"sedan", "pickup", "truck", "van", "suv", "all", "vehicles"}
        and name in asked
        and name not in vehicle.split()
        for other in chunks
        for name in other["vehicle"].lower().split()
    )


def patrick(
    text: str, chunk: dict, chunks: list[dict], vehicle: str | None = None
) -> str:
    """Patrick's reason for a pick ("ok" when his gates pass it); a chip is said aloud for him."""
    if vehicle is not None:
        text = f"{text} on the {vehicle.lower()}"
    if not _patrick_context(text, chunk, chunks):
        return "context_mismatch"
    if chunk["type"] == "hazard":
        return "ok"
    targets = set(retrieve.terms(text)) & _PATRICK_PARTS
    docs = {
        c["doc"]
        for c in chunks
        if c["type"] != "hazard"
        and _patrick_context(text, c, chunks)
        and targets <= set(retrieve.terms(jev.passage_text(c)))
    }
    return (
        "ok"
        if len(docs) <= 1 and (not docs or chunk["doc"] in docs)
        else "ambiguous_job"
    )


def check(
    text: str,
    chunk: dict,
    chunks: list[dict],
    vocab: Vocab,
    *,
    vehicle: str | None = None,
) -> GateResult:
    """Whether the picked chunk may answer `text`; see the module docstring for the rule."""
    result = _rule(text, chunk, chunks, vocab, vehicle)
    if result.ok and PATRICK_VETO:
        reason = patrick(text, chunk, chunks, vehicle)
        if reason != "ok":
            return GateResult(False, reason, [])
    return result
