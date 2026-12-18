from collections.abc import Sequence

from django.conf import settings
from django.db import transaction
from pydantic import BaseModel

from catalog.models import ContentStatus, Term, TermType, Track

from .gemini import AnnotationClient, Prompt, SaveReport, describe_track, request_structured
from .lrc import LyricLine
from .models import Passage, Phrase, PhraseOrigin
from .timing import find_fragment, keep_non_overlapping, opening_of, seconds_for

BREAKDOWN_MODEL_DEFAULT = "gemini-3.8-flash"
MAX_KNOWN_TERMS = 300
QUOTE_MAX_LENGTH = 120
NOTE_MAX_LENGTH = 300

BREAKDOWN_PROMPT = """You explain English-language rap to Russian-speaking listeners from the CIS. They read the original lyrics; your job is what they would miss. Write everything in natural Russian.

You get a track's numbered lyric lines and the names of terms already in the glossary.

1. passages: pick the dense passages, usually 2 to 6 lines, where a listener would miss what is going on. Skip lines that are clear on their own. Passages must not overlap. For each:
- first_line, last_line: the line numbers, inclusive.
- wordplay: double meanings, sound links, puns and setups that pay off across lines, for example "pop culture" turning into "pop toasters". Quote the English words and explain them. Leave it empty when there is no wordplay.
- meaning: the plain sense of these lines. Always fill it.
- interpretation: what the artist is saying between the lines. This is a reading, not a fact. Leave it empty when you aren't sure.

2. terms: named references a listener from the CIS wouldn't know: people, places, events, brands, religious references, and slang worth a glossary card. For each:
- line_index: the number of the line.
- quote: the exact phrase from that line, copied character for character, under 120 characters.
- term_name: the usual written form. If it matches one of the known terms, use that name exactly.
- term_type: one of slang, person, place, event, brand, religion, other.
- explanation: 2 to 4 plain English sentences about the term itself.
- explanation_ru: the same explanation in natural Russian.
- sources: 1 to 3 URLs that support the explanation. Give only exact addresses you are sure exist, preferably English Wikipedia articles. Every URL is checked; dead links are thrown away.
- note: one Russian sentence on what the reference means in this line.

Don't invent facts or sources. If you aren't sure about something, leave it out. One term per item."""


class PassageItem(BaseModel):
    first_line: int
    last_line: int
    wordplay: str
    meaning: str
    interpretation: str


class TermItem(BaseModel):
    line_index: int
    quote: str
    term_name: str
    term_type: str
    explanation: str
    explanation_ru: str
    sources: list[str]
    note: str


class BreakdownResult(BaseModel):
    passages: list[PassageItem]
    terms: list[TermItem]


def generate_breakdown(track: Track, lines: Sequence[LyricLine], client: AnnotationClient) -> BreakdownResult:
    prompt = Prompt(
        model=settings.GEMINI_BREAKDOWN_MODEL or BREAKDOWN_MODEL_DEFAULT,
        system_instruction=BREAKDOWN_PROMPT,
        request_text=f"{describe_track(track, lines)}\n\nKnown terms: {known_term_names()}",
    )
    return request_structured(client, prompt, BreakdownResult)


def known_term_names() -> str:
    names = Term.objects.order_by("name").values_list("name", flat=True)[:MAX_KNOWN_TERMS]
    return ", ".join(names) or "none yet"


@transaction.atomic
def save_breakdown(track: Track, lines: Sequence[LyricLine], result: BreakdownResult) -> SaveReport:
    Passage.objects.filter(track=track).delete()
    Phrase.objects.filter(track=track, origin=PhraseOrigin.BREAKDOWN).delete()
    passages = usable_passages(result.passages, lines)
    Passage.objects.bulk_create(build_passage(track, lines, passage) for passage in passages)
    terms = usable_terms(result.terms, lines)
    for term_item in terms:
        create_term_phrase(track, lines, term_item)
    saved = len(passages) + len(terms)
    return SaveReport(saved=saved, dropped=len(result.passages) + len(result.terms) - saved)


def usable_passages(passages: Sequence[PassageItem], lines: Sequence[LyricLine]) -> list[PassageItem]:
    candidates = [passage for passage in passages if is_usable_passage(passage, lines)]
    spans = [(passage.first_line, passage.last_line + 1) for passage in candidates]
    return [candidates[index] for index in keep_non_overlapping(spans)]


def is_usable_passage(passage: PassageItem, lines: Sequence[LyricLine]) -> bool:
    return 0 <= passage.first_line <= passage.last_line < len(lines) and bool(passage.meaning.strip())


def build_passage(track: Track, lines: Sequence[LyricLine], passage: PassageItem) -> Passage:
    return Passage(
        track=track,
        first_line=passage.first_line,
        last_line=passage.last_line,
        seconds=seconds_for(track, lines, passage.first_line),
        first_line_text=opening_of(lines[passage.first_line].text),
        wordplay=passage.wordplay.strip(),
        meaning=passage.meaning.strip(),
        interpretation=passage.interpretation.strip(),
    )


def usable_terms(terms: Sequence[TermItem], lines: Sequence[LyricLine]) -> list[TermItem]:
    by_line: dict[int, list[TermItem]] = {}
    for term_item in terms:
        if is_usable_term(term_item, lines):
            by_line.setdefault(term_item.line_index, []).append(term_item)
    return [kept for line_index, group in by_line.items() for kept in non_overlapping(group, lines[line_index].text)]


def is_usable_term(term_item: TermItem, lines: Sequence[LyricLine]) -> bool:
    texts = [term_item.quote, term_item.term_name, term_item.explanation, term_item.explanation_ru, term_item.note]
    return (
        0 <= term_item.line_index < len(lines)
        and all(text.strip() for text in texts)
        and len(term_item.quote.strip()) <= QUOTE_MAX_LENGTH
        and len(term_item.note.strip()) <= NOTE_MAX_LENGTH
        and find_fragment(lines[term_item.line_index].text, term_item.quote.strip()) >= 0
        and term_item.term_type in TermType.values
        and any(source.strip() for source in term_item.sources)
    )


def non_overlapping(group: Sequence[TermItem], line_text: str) -> list[TermItem]:
    spans = [span_of(line_text, term_item.quote.strip()) for term_item in group]
    return [group[index] for index in keep_non_overlapping(spans)]


def span_of(text: str, fragment: str) -> tuple[int, int]:
    start = find_fragment(text, fragment)
    return (start, start + len(fragment))


def create_term_phrase(track: Track, lines: Sequence[LyricLine], term_item: TermItem) -> Phrase:
    return Phrase.objects.create(
        track=track,
        line_index=term_item.line_index,
        seconds=seconds_for(track, lines, term_item.line_index),
        original=term_item.quote.strip(),
        note=term_item.note.strip(),
        term=find_or_create_term(term_item),
        origin=PhraseOrigin.BREAKDOWN,
    )


def find_or_create_term(term_item: TermItem) -> Term:
    existing = Term.objects.filter(name__iexact=term_item.term_name.strip()).first()
    if existing is not None:
        return existing
    return Term.objects.create(
        name=term_item.term_name.strip(),
        type=term_item.term_type,
        explanation=term_item.explanation.strip(),
        explanation_ru=term_item.explanation_ru.strip(),
        sources="\n".join(source.strip() for source in term_item.sources if source.strip()),
        status=ContentStatus.AI_GENERATED,
    )
