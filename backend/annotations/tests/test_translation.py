from django.test import TestCase, override_settings
from google.genai import errors

from annotations.gemini import QUOTA_EXHAUSTED, GenerationFailed, SaveReport
from annotations.lrc import LyricLine
from annotations.models import LineTranslation, Passage, Phrase, PhraseOrigin
from annotations.translation import (
    TRANSLATION_MODEL_DEFAULT,
    TranslatedLine,
    TranslationPhrase,
    TranslationResult,
    generate_translation,
    save_translation,
)
from catalog.models import Album, Artist, Track

from .fakes import answered, fake_client

LINES = [
    LyricLine(0, 3.2, "The renegade, you been afraid I penetrate pop culture"),
    LyricLine(1, 8.9, "Bring 'em a lot closer to the block where they pop toasters"),
]
TRANSLATED = [
    TranslatedLine(line_index=0, text="Отступник — вы боялись, что я ворвусь в поп-культуру"),
    TranslatedLine(line_index=1, text="Приведу их ближе к району, где палят из пушек"),
]


def toasters(**overrides: object) -> TranslationPhrase:
    values = {"line_index": 1, "original": "pop toasters", "translated": "палят из пушек", "note": "toaster — сленг: пушка"}
    return TranslationPhrase(**{**values, **overrides})


def result_with(*phrases: TranslationPhrase, lines: list[TranslatedLine] | None = None) -> TranslationResult:
    return TranslationResult(lines=TRANSLATED if lines is None else lines, phrases=list(phrases))


class TranslationTestCase(TestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Jay-Z")
        album = Album.objects.create(title="The Blueprint", artist=artist)
        self.track = Track.objects.create(title="Renegade", album=album, duration_seconds=337)


class SaveTranslationTests(TranslationTestCase):
    def test_saves_lines_and_phrases(self) -> None:
        report = save_translation(self.track, LINES, result_with(toasters()))

        phrase = Phrase.objects.get(track=self.track)
        self.assertEqual(report, SaveReport(saved=3, dropped=0))
        self.assertEqual(self.track.line_translations.count(), 2)
        self.assertEqual((phrase.seconds, phrase.origin, phrase.translated), (8, PhraseOrigin.TRANSLATION, "палят из пушек"))

    def test_drops_line_out_of_range(self) -> None:
        lines = [*TRANSLATED, TranslatedLine(line_index=9, text="лишняя")]

        report = save_translation(self.track, LINES, result_with(lines=lines))

        self.assertEqual(report.dropped, 1)
        self.assertFalse(LineTranslation.objects.filter(line_index=9).exists())

    def test_drops_phrase_not_in_line(self) -> None:
        report = save_translation(self.track, LINES, result_with(toasters(original="roadsters")))

        self.assertEqual(report.dropped, 1)
        self.assertFalse(Phrase.objects.exists())

    def test_blanks_translated_fragment_not_in_translation(self) -> None:
        save_translation(self.track, LINES, result_with(toasters(translated="стреляют")))

        self.assertEqual(Phrase.objects.get().translated, "")

    def test_drops_overlapping_phrases_in_one_line(self) -> None:
        overlapping = toasters(original="toasters", translated="пушек", note="пушки")

        report = save_translation(self.track, LINES, result_with(toasters(), overlapping))

        self.assertEqual(report.dropped, 1)
        self.assertEqual(list(Phrase.objects.values_list("original", flat=True)), ["pop toasters"])

    def test_save_replaces_only_translation_data(self) -> None:
        LineTranslation.objects.create(track=self.track, line_index=5, text="старая")
        Phrase.objects.create(
            track=self.track, line_index=0, seconds=3, original="renegade", note="отступник", origin=PhraseOrigin.BREAKDOWN
        )
        Passage.objects.create(track=self.track, first_line=0, last_line=1, seconds=3, first_line_text="The", meaning="…")

        save_translation(self.track, LINES, result_with(toasters()))

        self.assertFalse(LineTranslation.objects.filter(line_index=5).exists())
        self.assertTrue(Phrase.objects.filter(origin=PhraseOrigin.BREAKDOWN).exists())
        self.assertEqual(Passage.objects.count(), 1)


class GenerateTranslationTests(TranslationTestCase):
    def test_returns_validated_answer(self) -> None:
        client, models = fake_client(answered(result_with(toasters())))

        result = generate_translation(self.track, LINES, client)

        self.assertEqual(result.phrases[0].original, "pop toasters")
        self.assertIn("1: Bring 'em a lot closer", models.calls[0]["contents"])
        self.assertFalse(models.calls[0]["config"].tools)

    def test_uses_default_model_when_setting_empty(self) -> None:
        client, models = fake_client(answered(result_with()))

        generate_translation(self.track, LINES, client)

        self.assertEqual(models.calls[0]["model"], TRANSLATION_MODEL_DEFAULT)
        self.assertEqual(TRANSLATION_MODEL_DEFAULT, "gemini-3.5-flash-lite")

    @override_settings(GEMINI_TRANSLATION_MODEL="custom-model")
    def test_uses_translation_model_setting(self) -> None:
        client, models = fake_client(answered(result_with()))

        generate_translation(self.track, LINES, client)

        self.assertEqual(models.calls[0]["model"], "custom-model")

    def test_quota_error_raises_generation_failed(self) -> None:
        client, _ = fake_client(errors.ClientError(429, {"error": {"message": "quota"}}))

        with self.assertRaisesMessage(GenerationFailed, QUOTA_EXHAUSTED):
            generate_translation(self.track, LINES, client)
