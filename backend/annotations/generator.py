from collections.abc import Sequence
from typing import NamedTuple, Protocol

from django.conf import settings
from django.db import transaction
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from catalog.models import ContentStatus, Term, TermType, Track, TrackReference

from .lrc import LyricLine

DEFAULT_MODEL = "gemini-3.8-flash"
HTTP_TOO_MANY_REQUESTS = 429
MAX_KNOWN_TERMS = 300
QUOTA_EXHAUSTED = "Gemini's free quota is used up for now. Try again later."
NO_ANSWER = "Gemini returned no answer for this track."
BAD_ANSWER = "Gemini's answer didn't match the annotation format."
QUOTE_MAX_LENGTH = 120
CONTEXT_NOTE_MAX_LENGTH = 300

SYSTEM_PROMPT = """You annotate hip-hop lyrics for listeners who don't share the culture they come from.

You get a track's numbered lyric lines. Pick only the lines where a listener who isn't a native speaker, or isn't from that scene, would miss the meaning: slang, people, places, events, brands, religious references and similar. Skip lines that are clear on their own.

For each annotation:
- line_index: the number of the line.
- quote: the exact phrase from that line that needs explaining, copied character for character, under 120 characters. Never quote more than that phrase.
- term_name: the thing being explained, in its usual written form. If it matches one of the known terms you are given, use that name exactly.
- term_type: one of slang, person, place, event, brand, religion, other.
- explanation: 2 to 4 plain English sentences about the term itself, for someone who has never heard of it.
- explanation_ru: the same explanation in natural Russian.
- sources: 1 to 3 URLs that support the explanation. Give only exact addresses you are sure exist, preferably English Wikipedia articles or other long-lived reference pages. Every URL is opened and checked; dead links are thrown away.
- context_note: one sentence on what the reference means in this line.

Don't invent facts or sources. If you aren't sure about a reference, leave that line out. One term per annotation."""


class GenerationFailed(Exception):
    pass


class AnnotationItem(BaseModel):
    line_index: int
    quote: str
    term_name: str
    term_type: str
    explanation: str
    explanation_ru: str
    sources: list[str]
    context_note: str


class AnnotationSet(BaseModel):
    items: list[AnnotationItem]


class SaveReport(NamedTuple):
    saved: int
    dropped: int


class ModelsApi(Protocol):
    def generate_content(self, **kwargs: object) -> object: ...


class AnnotationClient(Protocol):
    models: ModelsApi


def generate_annotations(
    track: Track, lines: Sequence[LyricLine], client: AnnotationClient
) -> AnnotationSet:
    answer = request_annotations(client, build_request_text(track, lines))
    if not answer:
        raise GenerationFailed(NO_ANSWER)
    try:
        return AnnotationSet.model_validate_json(answer)
    except ValidationError as error:
        raise GenerationFailed(BAD_ANSWER) from error


def request_annotations(client: AnnotationClient, request_text: str) -> str | None:
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_json_schema=AnnotationSet.model_json_schema(),
    )
    try:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL or DEFAULT_MODEL, contents=request_text, config=config
        )
    except errors.ClientError as error:
        if error.code == HTTP_TOO_MANY_REQUESTS:
            raise GenerationFailed(QUOTA_EXHAUSTED) from error
        raise
    return response.text


def build_request_text(track: Track, lines: Sequence[LyricLine]) -> str:
    known_terms = ", ".join(Term.objects.order_by("name").values_list("name", flat=True)[:MAX_KNOWN_TERMS])
    numbered = "\n".join(f"{line.index}: {line.text}" for line in lines)
    return (
        f"Track: {track.title}\nArtist: {track.album.artist.name}\nAlbum: {track.album.title}\n"
        f"Known terms: {known_terms or 'none yet'}\n\nLyric lines:\n{numbered}"
    )


def clear_annotations(track: Track) -> None:
    TrackReference.objects.filter(track=track).delete()


@transaction.atomic
def save_annotations(track: Track, lines: Sequence[LyricLine], result: AnnotationSet) -> SaveReport:
    taken = set(TrackReference.objects.filter(track=track).values_list("term__name", "timestamp_seconds"))
    saved = 0
    for item in result.items:
        if not is_usable(item, lines):
            continue
        timestamp = timestamp_for(track, lines, item.line_index)
        term = find_or_create_term(item)
        if (term.name, timestamp) in taken:
            continue
        taken.add((term.name, timestamp))
        create_reference(track, term, item, timestamp)
        saved += 1
    return SaveReport(saved=saved, dropped=len(result.items) - saved)


def is_usable(item: AnnotationItem, lines: Sequence[LyricLine]) -> bool:
    texts = [item.quote, item.term_name, item.explanation, item.explanation_ru, item.context_note]
    return (
        0 <= item.line_index < len(lines)
        and all(text.strip() for text in texts)
        and item.quote.lower() in lines[item.line_index].text.lower()
        and len(item.quote) <= QUOTE_MAX_LENGTH
        and len(item.context_note) <= CONTEXT_NOTE_MAX_LENGTH
        and item.term_type in TermType.values
        and any(source.strip() for source in item.sources)
    )


def timestamp_for(track: Track, lines: Sequence[LyricLine], line_index: int) -> int:
    seconds = lines[line_index].seconds
    if seconds is not None:
        return int(seconds)
    return round(track.duration_seconds * line_index / len(lines))


def find_or_create_term(item: AnnotationItem) -> Term:
    existing = Term.objects.filter(name__iexact=item.term_name.strip()).first()
    if existing is not None:
        return existing
    return Term.objects.create(
        name=item.term_name.strip(),
        type=item.term_type,
        explanation=item.explanation.strip(),
        explanation_ru=item.explanation_ru.strip(),
        sources="\n".join(source.strip() for source in item.sources if source.strip()),
        status=ContentStatus.AI_GENERATED,
    )


def create_reference(track: Track, term: Term, item: AnnotationItem, timestamp: int) -> TrackReference:
    return TrackReference.objects.create(
        track=track,
        term=term,
        timestamp_seconds=timestamp,
        line_index=item.line_index,
        quote=item.quote.strip(),
        context_note=item.context_note.strip(),
    )
