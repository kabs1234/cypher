from dataclasses import dataclass, field
from types import SimpleNamespace

from django.test import TestCase

from annotations.generator import (
    MODEL,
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
class FakeMessages:
    responses: list
    calls: list = field(default_factory=list)

    def parse(self, **kwargs: object) -> SimpleNamespace:
        self.calls.append(kwargs)
        return self.responses.pop(0)


def fake_client(*responses: SimpleNamespace) -> tuple[SimpleNamespace, FakeMessages]:
    messages = FakeMessages(list(responses))
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def finished(result: AnnotationSet) -> SimpleNamespace:
    return SimpleNamespace(stop_reason="end_turn", parsed_output=result, content=[])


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
    def test_returns_parsed_output_and_uses_model_with_web_search(self) -> None:
        client, messages = fake_client(finished(AnnotationSet(items=[make_item()])))

        result = generate_annotations(self.track, SYNCED_LINES, client)

        self.assertEqual(result.items[0].term_name, "Compton")
        call = messages.calls[0]
        self.assertEqual(call["model"], MODEL)
        self.assertIn("web_search", [tool["name"] for tool in call["tools"]])
        self.assertIn("1: Watching Fox News at night", call["messages"][0]["content"])

    def test_pause_turn_continues_the_request(self) -> None:
        paused = SimpleNamespace(stop_reason="pause_turn", parsed_output=None, content=[])
        client, messages = fake_client(paused, finished(AnnotationSet(items=[])))

        generate_annotations(self.track, SYNCED_LINES, client)

        self.assertEqual(len(messages.calls), 2)

    def test_refusal_raises(self) -> None:
        refused = SimpleNamespace(stop_reason="refusal", parsed_output=None, content=[])
        client, _ = fake_client(refused)

        with self.assertRaises(GenerationFailed):
            generate_annotations(self.track, SYNCED_LINES, client)
