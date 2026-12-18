from types import SimpleNamespace

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from google.genai import errors

from annotations.breakdown import (
    BREAKDOWN_MODEL_DEFAULT,
    BreakdownResult,
    PassageItem,
    TermItem,
    generate_breakdown,
    save_breakdown,
)
from annotations.gemini import QUOTA_EXHAUSTED, GenerationFailed, SaveReport
from annotations.lrc import LyricLine
from annotations.models import LineTranslation, Passage, Phrase, PhraseOrigin
from annotations.timing import opening_of
from catalog.models import Album, Artist, ContentStatus, Term, TermType, Track
from library.models import UnclearMark

from .fakes import answered, fake_client

LINES = [
    LyricLine(0, 3.2, "The renegade, you been afraid I penetrate pop culture"),
    LyricLine(1, 8.9, "Bring 'em a lot closer to the block where they pop toasters"),
    LyricLine(2, 13.0, "Born in Compton, raised on the block"),
]


def make_passage(**overrides: object) -> PassageItem:
    values = {
        "first_line": 0,
        "last_line": 1,
        "wordplay": "«pop culture» → «pop toasters»",
        "meaning": "Он несёт улицу в поп-культуру.",
        "interpretation": "",
    }
    return PassageItem(**{**values, **overrides})


def make_term(**overrides: object) -> TermItem:
    values = {
        "line_index": 2,
        "quote": "Compton",
        "term_name": "Compton",
        "term_type": "place",
        "explanation": "A city in Los Angeles County.",
        "explanation_ru": "Город в округе Лос-Анджелес.",
        "sources": ["https://en.wikipedia.org/wiki/Compton,_California"],
        "note": "Он называет свой родной город.",
    }
    return TermItem(**{**values, **overrides})


def result_with(passages: list[PassageItem] | None = None, terms: list[TermItem] | None = None) -> BreakdownResult:
    return BreakdownResult(passages=passages or [], terms=terms or [])


class BreakdownTestCase(TestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Jay-Z")
        album = Album.objects.create(title="The Blueprint", artist=artist)
        self.track = Track.objects.create(title="Renegade", album=album, duration_seconds=337)


class SavePassageTests(BreakdownTestCase):
    def test_saves_passage_with_seconds_and_opening(self) -> None:
        report = save_breakdown(self.track, LINES, result_with([make_passage()]))

        passage = Passage.objects.get()
        self.assertEqual(report, SaveReport(saved=1, dropped=0))
        self.assertEqual(passage.seconds, 3)
        self.assertEqual(passage.first_line_text, opening_of(LINES[0].text))

    def test_drops_passage_with_bad_range(self) -> None:
        passages = [make_passage(first_line=1, last_line=0), make_passage(first_line=1, last_line=3)]

        report = save_breakdown(self.track, LINES, result_with(passages))

        self.assertEqual(report.dropped, 2)
        self.assertFalse(Passage.objects.exists())

    def test_drops_overlapping_passage(self) -> None:
        passages = [make_passage(), make_passage(first_line=1, last_line=2)]

        report = save_breakdown(self.track, LINES, result_with(passages))

        self.assertEqual(report.dropped, 1)
        self.assertEqual(list(Passage.objects.values_list("first_line", flat=True)), [0])

    def test_drops_passage_without_meaning(self) -> None:
        passages = [make_passage(meaning=" "), make_passage(first_line=2, last_line=2, wordplay="", interpretation="")]

        save_breakdown(self.track, LINES, result_with(passages))

        passage = Passage.objects.get()
        self.assertEqual((passage.first_line, passage.wordplay, passage.interpretation), (2, "", ""))


class SaveTermTests(BreakdownTestCase):
    def test_term_creates_breakdown_phrase_linked_to_term(self) -> None:
        save_breakdown(self.track, LINES, result_with(terms=[make_term()]))

        phrase = Phrase.objects.get()
        self.assertEqual((phrase.origin, phrase.term.name, phrase.translated), (PhraseOrigin.BREAKDOWN, "Compton", ""))
        self.assertEqual((phrase.note, phrase.seconds, phrase.line_index), ("Он называет свой родной город.", 13, 2))
        self.assertEqual(phrase.term.explanation_ru, "Город в округе Лос-Анджелес.")
        self.assertEqual(phrase.term.status, ContentStatus.AI_GENERATED)

    def test_term_reuses_existing_term_case_insensitive(self) -> None:
        Term.objects.create(
            name="Compton", type=TermType.PLACE, explanation="Checked by an editor.", sources="x",
            status=ContentStatus.REVIEWED,
        )

        save_breakdown(self.track, LINES, result_with(terms=[make_term(term_name="compton")]))

        self.assertEqual(Term.objects.get().explanation, "Checked by an editor.")
        self.assertEqual(Phrase.objects.get().term.name, "Compton")

    def test_term_rules_match_old_generator(self) -> None:
        terms = [
            make_term(),
            make_term(line_index=9),
            make_term(quote="Brooklyn"),
            make_term(term_name="Thing", term_type="vibe"),
            make_term(term_name="Block", quote="block", sources=[]),
            make_term(term_name="Long", quote="x" * 121),
        ]

        report = save_breakdown(self.track, LINES, result_with(terms=terms))

        self.assertEqual(report, SaveReport(saved=1, dropped=5))

    def test_same_term_on_same_line_saved_once(self) -> None:
        report = save_breakdown(self.track, LINES, result_with(terms=[make_term(), make_term()]))

        self.assertEqual(report, SaveReport(saved=1, dropped=1))

    def test_unsynced_lines_get_estimated_seconds(self) -> None:
        lines = [LyricLine(index, None, f"line {index} Compton") for index in range(4)]

        save_breakdown(self.track, lines, result_with(terms=[make_term()]))

        self.assertEqual(Phrase.objects.get().seconds, round(337 * 2 / 4))


class StepIsolationTests(BreakdownTestCase):
    def test_breakdown_keeps_translation_data(self) -> None:
        LineTranslation.objects.create(track=self.track, line_index=0, text="Отступник")
        Phrase.objects.create(
            track=self.track, line_index=1, seconds=8, original="pop toasters", note="пушки",
            origin=PhraseOrigin.TRANSLATION,
        )

        save_breakdown(self.track, LINES, result_with([make_passage()]))

        self.assertEqual(LineTranslation.objects.count(), 1)
        self.assertTrue(Phrase.objects.filter(origin=PhraseOrigin.TRANSLATION).exists())

    def test_breakdown_clears_old_passages_and_marks(self) -> None:
        old = Passage.objects.create(track=self.track, first_line=2, last_line=2, seconds=13, first_line_text="Born", meaning="…")
        UnclearMark.objects.create(user=User.objects.create_user("ann"), passage=old)
        Phrase.objects.create(
            track=self.track, line_index=0, seconds=3, original="renegade", note="старая", origin=PhraseOrigin.BREAKDOWN
        )

        save_breakdown(self.track, LINES, result_with([make_passage()]))

        self.assertEqual(list(Passage.objects.values_list("first_line", flat=True)), [0])
        self.assertFalse(UnclearMark.objects.exists())
        self.assertFalse(Phrase.objects.filter(origin=PhraseOrigin.BREAKDOWN).exists())


class GenerateBreakdownTests(BreakdownTestCase):
    def test_returns_validated_answer_with_known_terms(self) -> None:
        Term.objects.create(name="Fox News", type=TermType.BRAND, explanation="x", sources="x")
        client, models = fake_client(answered(result_with([make_passage()], [make_term()])))

        result = generate_breakdown(self.track, LINES, client)

        self.assertEqual(result.terms[0].term_name, "Compton")
        self.assertIn("Known terms: Fox News", models.calls[0]["contents"])
        self.assertIn("2: Born in Compton", models.calls[0]["contents"])
        self.assertFalse(models.calls[0]["config"].tools)

    def test_uses_default_model_when_setting_empty(self) -> None:
        client, models = fake_client(answered(result_with()))

        generate_breakdown(self.track, LINES, client)

        self.assertEqual(models.calls[0]["model"], BREAKDOWN_MODEL_DEFAULT)
        self.assertEqual(BREAKDOWN_MODEL_DEFAULT, "gemini-3.8-flash")

    @override_settings(GEMINI_BREAKDOWN_MODEL="custom-model")
    def test_uses_breakdown_model_setting(self) -> None:
        client, models = fake_client(answered(result_with()))

        generate_breakdown(self.track, LINES, client)

        self.assertEqual(models.calls[0]["model"], "custom-model")

    def test_answer_that_breaks_the_schema_raises(self) -> None:
        client, _ = fake_client(SimpleNamespace(text='{"passages": [{"first_line": "zero"}]}'))

        with self.assertRaises(GenerationFailed):
            generate_breakdown(self.track, LINES, client)

    def test_quota_error_raises_generation_failed(self) -> None:
        client, _ = fake_client(errors.ClientError(429, {"error": {"message": "quota"}}))

        with self.assertRaisesMessage(GenerationFailed, QUOTA_EXHAUSTED):
            generate_breakdown(self.track, LINES, client)
