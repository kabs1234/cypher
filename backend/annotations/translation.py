from collections.abc import Sequence

from django.conf import settings
from django.db import transaction
from pydantic import BaseModel

from catalog.models import Track

from .gemini import AnnotationClient, Prompt, SaveReport, describe_track, request_structured
from .lrc import LyricLine
from .models import LineTranslation, Phrase, PhraseOrigin
from .timing import find_fragment, keep_non_overlapping, seconds_for

TRANSLATION_MODEL_DEFAULT = "gemini-3.5-flash-lite"
ORIGINAL_MAX_LENGTH = 120
TRANSLATED_MAX_LENGTH = 200
NOTE_MAX_LENGTH = 300

TRANSLATION_PROMPT = """You help Russian-speaking listeners from the CIS read English-language rap.

You get a track's numbered lyric lines. Do two things, both in natural Russian.

1. lines: translate every line, one entry per line_index. Keep the sense of the slang and the tone, not a word-for-word gloss. Never merge or skip lines.

2. phrases: pick the multi-word slang, idioms and expressions in the original that a Russian speaker would miss. For each:
- line_index: the line it is in.
- original: the phrase copied character for character from that original line, under 120 characters.
- translated: the matching words copied character for character from your Russian translation of that same line.
- note: a short Russian note on what it means, for example "toaster — сленг: пушка". Under 300 characters.

Phrases in one line must not overlap. Leave out phrases that are clear on their own. Don't invent meanings: if you aren't sure, leave the phrase out."""


class TranslatedLine(BaseModel):
    line_index: int
    text: str


class TranslationPhrase(BaseModel):
    line_index: int
    original: str
    translated: str
    note: str


class TranslationResult(BaseModel):
    lines: list[TranslatedLine]
    phrases: list[TranslationPhrase]


def generate_translation(track: Track, lines: Sequence[LyricLine], client: AnnotationClient) -> TranslationResult:
    prompt = Prompt(
        model=settings.GEMINI_TRANSLATION_MODEL or TRANSLATION_MODEL_DEFAULT,
        system_instruction=TRANSLATION_PROMPT,
        request_text=describe_track(track, lines),
    )
    return request_structured(client, prompt, TranslationResult)


@transaction.atomic
def save_translation(track: Track, lines: Sequence[LyricLine], result: TranslationResult) -> SaveReport:
    LineTranslation.objects.filter(track=track).delete()
    Phrase.objects.filter(track=track, origin=PhraseOrigin.TRANSLATION).delete()
    translations = usable_lines(result.lines, lines)
    LineTranslation.objects.bulk_create(
        LineTranslation(track=track, line_index=index, text=text) for index, text in translations.items()
    )
    phrases = usable_phrases(result.phrases, lines)
    Phrase.objects.bulk_create(build_phrase(track, lines, translations, phrase) for phrase in phrases)
    saved = len(translations) + len(phrases)
    return SaveReport(saved=saved, dropped=len(result.lines) + len(result.phrases) - saved)


def usable_lines(translated: Sequence[TranslatedLine], lines: Sequence[LyricLine]) -> dict[int, str]:
    usable: dict[int, str] = {}
    for line in translated:
        if 0 <= line.line_index < len(lines) and line.text.strip() and line.line_index not in usable:
            usable[line.line_index] = line.text.strip()
    return usable


def usable_phrases(phrases: Sequence[TranslationPhrase], lines: Sequence[LyricLine]) -> list[TranslationPhrase]:
    candidates = [phrase for phrase in phrases if is_usable_phrase(phrase, lines)]
    by_line: dict[int, list[TranslationPhrase]] = {}
    for phrase in candidates:
        by_line.setdefault(phrase.line_index, []).append(phrase)
    return [kept for line_index, group in by_line.items() for kept in non_overlapping(group, lines[line_index].text)]


def is_usable_phrase(phrase: TranslationPhrase, lines: Sequence[LyricLine]) -> bool:
    original = phrase.original.strip()
    return (
        0 <= phrase.line_index < len(lines)
        and 0 < len(original) <= ORIGINAL_MAX_LENGTH
        and 0 < len(phrase.note.strip()) <= NOTE_MAX_LENGTH
        and find_fragment(lines[phrase.line_index].text, original) >= 0
    )


def non_overlapping(group: Sequence[TranslationPhrase], line_text: str) -> list[TranslationPhrase]:
    spans = [span_of(line_text, phrase.original.strip()) for phrase in group]
    return [group[index] for index in keep_non_overlapping(spans)]


def span_of(text: str, fragment: str) -> tuple[int, int]:
    start = find_fragment(text, fragment)
    return (start, start + len(fragment))


def build_phrase(
    track: Track, lines: Sequence[LyricLine], translations: dict[int, str], phrase: TranslationPhrase
) -> Phrase:
    translated = phrase.translated.strip()
    line_translation = translations.get(phrase.line_index, "")
    fits = 0 < len(translated) <= TRANSLATED_MAX_LENGTH and find_fragment(line_translation, translated) >= 0
    return Phrase(
        track=track,
        line_index=phrase.line_index,
        seconds=seconds_for(track, lines, phrase.line_index),
        original=phrase.original.strip(),
        translated=translated if fits else "",
        note=phrase.note.strip(),
        origin=PhraseOrigin.TRANSLATION,
    )
