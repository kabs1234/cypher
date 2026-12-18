from dataclasses import dataclass, field
from types import SimpleNamespace

from django.test import TestCase, override_settings
from google.genai import errors

from annotations.generator import (
    DEFAULT_MODEL,
    QUOTA_EXHAUSTED,
    AnnotationItem,
    AnnotationSet,
    GenerationFailed,
    SaveReport,
    clear_annotations,
    generate_annotations,
    save_annotations,
)
from annotations.lrc import LyricLine
from catalog.models import Album, Artist, ContentStatus, Term, TermType, Track, TrackReference

SYNCED_LINES = [
    LyricLine(0, 1.0, "Born in Compton, raised on the block"),
    LyricLine(1, 4.5, "Watching Fox News at night"),
]


def make_item(**overrides: object) -> AnnotationItem:
    values = {
        "line_index": 0,
        "quote": "Compton",
        "term_name": "Compton",
        "term_type": "place",
        "explanation": "A city in Los Angeles County.",
        "explanation_ru": "Город в округе Лос-Анджелес.",
        "sources": ["https://en.wikipedia.org/wiki/Compton,_California"],
        "context_note": "He names his hometown.",
    }
    return AnnotationItem(**{**values, **overrides})


@dataclass
class FakeModels:
    responses: list
    calls: list = field(default_factory=list)

    def generate_content(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        outcome = self.responses.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def fake_client(*responses: object) -> tuple[SimpleNamespace, FakeModels]:
    models = FakeModels(list(responses))
    return SimpleNamespace(models=models), models


def answered(result: AnnotationSet) -> SimpleNamespace:
    return SimpleNamespace(text=result.model_dump_json())


class GeneratorTestCase(TestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Kendrick Lamar")
        album = Album.objects.create(title="DAMN.", artist=artist)
        self.track = Track.objects.create(title="DNA.", album=album, duration_seconds=200)


class SaveAnnotationsTests(GeneratorTestCase):
    def test_valid_item_creates_term_and_line_reference(self) -> None:
        report = save_annotations(self.track, SYNCED_LINES, AnnotationSet(items=[make_item()]))

        reference = TrackReference.objects.get(track=self.track)
        self.assertEqual(report, SaveReport(saved=1, dropped=0))
        self.assertEqual((reference.line_index, reference.quote, reference.timestamp_seconds), (0, "Compton", 1))
        self.assertEqual(reference.term.explanation_ru, "Город в округе Лос-Анджелес.")
        self.assertEqual(reference.term.status, ContentStatus.AI_GENERATED)

    def test_invalid_items_are_dropped(self) -> None:
        items = [
            make_item(),
            make_item(line_index=9),
            make_item(quote="Brooklyn"),
            make_item(term_name="Thing", term_type="vibe"),
            make_item(term_name="Fox News", line_index=1, quote="Fox News", sources=[]),
        ]

        report = save_annotations(self.track, SYNCED_LINES, AnnotationSet(items=items))

        self.assertEqual(report, SaveReport(saved=1, dropped=4))

    def test_reviewed_term_is_not_overwritten(self) -> None:
        Term.objects.create(
            name="Compton", type=TermType.PLACE, explanation="Checked by an editor.", sources="x",
            status=ContentStatus.REVIEWED,
        )

        save_annotations(self.track, SYNCED_LINES, AnnotationSet(items=[make_item(term_name="compton")]))

        self.assertEqual(Term.objects.get(name="Compton").explanation, "Checked by an editor.")
        self.assertEqual(Term.objects.count(), 1)

    def test_unsynced_lines_get_estimated_timestamps(self) -> None:
        lines = [LyricLine(index, None, f"line {index} Compton") for index in range(4)]

        save_annotations(self.track, lines, AnnotationSet(items=[make_item(line_index=2)]))

        self.assertEqual(TrackReference.objects.get().timestamp_seconds, 100)

    def test_duplicate_term_on_same_line_is_saved_once(self) -> None:
        report = save_annotations(self.track, SYNCED_LINES, AnnotationSet(items=[make_item(), make_item()]))

        self.assertEqual(report, SaveReport(saved=1, dropped=1))

    def test_clear_annotations_removes_track_references(self) -> None:
        save_annotations(self.track, SYNCED_LINES, AnnotationSet(items=[make_item()]))

        clear_annotations(self.track)

        self.assertFalse(TrackReference.objects.filter(track=self.track).exists())


class GenerateAnnotationsTests(GeneratorTestCase):
    def test_returns_validated_output_without_search_tools(self) -> None:
        client, models = fake_client(answered(AnnotationSet(items=[make_item()])))

        result = generate_annotations(self.track, SYNCED_LINES, client)

        self.assertEqual(result.items[0].term_name, "Compton")
        call = models.calls[0]
        self.assertEqual(call["model"], DEFAULT_MODEL)
        self.assertIn("1: Watching Fox News at night", call["contents"])
        config = call["config"]
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertFalse(config.tools)

    @override_settings(GEMINI_MODEL="gemini-3.5-flash-lite")
    def test_model_comes_from_settings(self) -> None:
        client, models = fake_client(answered(AnnotationSet(items=[])))

        generate_annotations(self.track, SYNCED_LINES, client)

        self.assertEqual(models.calls[0]["model"], "gemini-3.5-flash-lite")

    def test_empty_answer_raises(self) -> None:
        client, _ = fake_client(SimpleNamespace(text=None))

        with self.assertRaises(GenerationFailed):
            generate_annotations(self.track, SYNCED_LINES, client)

    def test_answer_that_breaks_the_schema_raises(self) -> None:
        client, _ = fake_client(SimpleNamespace(text='{"items": [{"line_index": "zero"}]}'))

        with self.assertRaises(GenerationFailed):
            generate_annotations(self.track, SYNCED_LINES, client)

    def test_used_up_free_quota_raises_a_readable_error(self) -> None:
        client, _ = fake_client(errors.ClientError(429, {"error": {"message": "Resource exhausted"}}))

        with self.assertRaisesMessage(GenerationFailed, QUOTA_EXHAUSTED):
            generate_annotations(self.track, SYNCED_LINES, client)
