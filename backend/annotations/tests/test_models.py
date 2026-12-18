from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from annotations.models import GenerationJob, LineTranslation, Passage, Phrase, PhraseOrigin
from catalog.models import Album, Artist, Track


def make_track() -> Track:
    artist = Artist.objects.create(name="Jay-Z")
    album = Album.objects.create(title="The Blueprint", artist=artist)
    return Track.objects.create(title="Renegade", album=album, track_number=12, duration_seconds=337)


class ReadingModelTests(TestCase):
    def setUp(self) -> None:
        self.track = make_track()

    def test_line_translation_unique_per_line(self) -> None:
        LineTranslation.objects.create(track=self.track, line_index=0, text="Отступник")

        with self.assertRaises(IntegrityError), transaction.atomic():
            LineTranslation.objects.create(track=self.track, line_index=0, text="Другой")

    def test_phrase_unique_per_line_fragment_origin(self) -> None:
        values = {"track": self.track, "line_index": 0, "seconds": 3, "original": "pop toasters", "note": "пушки"}
        Phrase.objects.create(origin=PhraseOrigin.TRANSLATION, **values)

        Phrase.objects.create(origin=PhraseOrigin.BREAKDOWN, **values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Phrase.objects.create(origin=PhraseOrigin.TRANSLATION, **values)

    def test_phrase_needs_note_or_term(self) -> None:
        phrase = Phrase(
            track=self.track, line_index=0, seconds=3, original="toasters", origin=PhraseOrigin.TRANSLATION
        )

        with self.assertRaises(ValidationError):
            phrase.full_clean()
        phrase.note = "сленг: пушка"
        phrase.full_clean()

    def test_passage_first_line_not_after_last(self) -> None:
        with self.assertRaises(IntegrityError), transaction.atomic():
            Passage.objects.create(
                track=self.track, first_line=3, last_line=2, seconds=10, first_line_text="The renegade", meaning="…"
            )

    def test_job_step_defaults_to_full(self) -> None:
        job = GenerationJob.objects.create(track=self.track)

        self.assertEqual(job.step, "full")
