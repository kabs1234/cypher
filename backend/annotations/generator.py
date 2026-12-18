from collections.abc import Sequence
from typing import NamedTuple, Protocol

from django.db import transaction
from pydantic import BaseModel

from catalog.models import ContentStatus, Term, TermType, Track, TrackReference

from .lrc import LyricLine

MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000
EFFORT = "medium"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
WEB_SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search", "max_uses": 8}
MAX_CONTINUATIONS = 5
MAX_KNOWN_TERMS = 300
QUOTE_MAX_LENGTH = 120
CONTEXT_NOTE_MAX_LENGTH = 300
REFUSED = "The model declined to annotate this track."
UNFINISHED = "The model did not finish annotating this track."

SYSTEM_PROMPT = """You annotate hip-hop lyrics for listeners who don't share the culture they come from.

You get a track's numbered lyric lines. Pick only the lines where a listener who isn't a native speaker, or isn't from that scene, would miss the meaning: slang, people, places, events, brands, religious references and similar. Skip lines that are clear on their own.

For each annotation:
- line_index: the number of the line.
- quote: the exact phrase from that line that needs explaining, copied character for character, under 120 characters. Never quote more than that phrase.
- term_name: the thing being explained, in its usual written form. If it matches one of the known terms you are given, use that name exactly.
- term_type: one of slang, person, place, event, brand, religion, other.
- explanation: 2 to 4 plain English sentences about the term itself, for someone who has never heard of it.
- explanation_ru: the same explanation in natural Russian.
- sources: 1 to 3 URLs you found with web search that support the explanation.
- context_note: one sentence on what the reference means in this line.

Use web search to check facts and find sources. Don't invent sources. One term per annotation."""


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


class MessagesApi(Protocol):
    def parse(self, **kwargs: object) -> object: ...


class BetaApi(Protocol):
    messages: MessagesApi


class ClaudeClient(Protocol):
    beta: BetaApi


def generate_annotations(track: Track, lines: Sequence[LyricLine], client: ClaudeClient) -> AnnotationSet:
    messages = [{"role": "user", "content": build_request_text(track, lines)}]
    for _ in range(MAX_CONTINUATIONS):
        response = request_annotations(client, messages)
        if response.stop_reason == "refusal":
            raise GenerationFailed(REFUSED)
        if response.stop_reason != "pause_turn":
            return finished_output(response)
        messages = [*messages, {"role": "assistant", "content": response.content}]
    raise GenerationFailed(UNFINISHED)


def request_annotations(client: ClaudeClient, messages: list[dict]) -> object:
    return client.beta.messages.parse(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_config={"effort": EFFORT},
        tools=[WEB_SEARCH_TOOL],
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=AnnotationSet,
    )


def finished_output(response: object) -> AnnotationSet:
    if response.parsed_output is None:
        raise GenerationFailed(UNFINISHED)
    return response.parsed_output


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
