import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from annotations.models import LineTranslation, Passage, Phrase, PhraseOrigin
from catalog.management.commands.seed import load_album_file
from catalog.models import Album, Artist, Term, TermType, Track

LONG_OPENING = "Bring 'em a lot closer to the block where they pop toasters"
LINE_TEXT = "Отступник — вы боялись, что я ворвусь в поп-культуру"


class ExportSeedTests(TestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Jay-Z", city_region="Brooklyn")
        self.album = Album.objects.create(title="The Blueprint", release_year=2001, artist=artist)
        track = Track.objects.create(title="Renegade", album=self.album, track_number=12, duration_seconds=337, lrclib_id=5)
        marcy = Term.objects.create(name="Marcy", type=TermType.PLACE, explanation="Housing.", sources="https://a\nhttps://b")
        Term.objects.create(name="Unrelated", type=TermType.OTHER, explanation="x", sources="x")
        Passage.objects.create(
            track=track, first_line=0, last_line=1, seconds=3, first_line_text=LONG_OPENING[:40],
            wordplay="игра", meaning="смысл",
        )
        Phrase.objects.create(
            track=track, line_index=0, seconds=3, original="pop culture", translated="поп-культуру",
            note="поп-культура", origin=PhraseOrigin.TRANSLATION,
        )
        Phrase.objects.create(
            track=track, line_index=4, seconds=21, original="Marcy", note="район", term=marcy, origin=PhraseOrigin.BREAKDOWN
        )
        LineTranslation.objects.create(track=track, line_index=0, text=LINE_TEXT)

    def export(self, directory: str) -> Path:
        output = Path(directory) / "album.json"
        call_command("export_seed", "--album", str(self.album.id), "--output", str(output), stdout=StringIO())
        return output

    def test_export_round_trips(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = self.export(directory)
            Artist.objects.all().delete()
            Term.objects.all().delete()
            load_album_file(output)

        self.assertEqual((Passage.objects.count(), Phrase.objects.count()), (1, 2))
        self.assertEqual(Phrase.objects.get(origin=PhraseOrigin.BREAKDOWN).term.sources, "https://a\nhttps://b")
        self.assertFalse(LineTranslation.objects.exists())

    def test_export_has_no_line_translations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            text = self.export(directory).read_text(encoding="utf-8")

        data = json.loads(text)
        self.assertNotIn("line_translations", data)
        self.assertNotIn(LINE_TEXT, text)

    def test_export_includes_only_terms_its_phrases_use(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data = json.loads(self.export(directory).read_text(encoding="utf-8"))

        self.assertEqual([term["name"] for term in data["terms"]], ["Marcy"])

    def test_export_caps_first_line_text(self) -> None:
        Passage.objects.update(first_line_text="x" * 40)
        with tempfile.TemporaryDirectory() as directory:
            data = json.loads(self.export(directory).read_text(encoding="utf-8"))

        self.assertTrue(all(len(passage["first_line_text"]) <= 40 for passage in data["passages"]))
        self.assertEqual(data["tracks"], [{"track_number": 12, "title": "Renegade", "duration_seconds": 337, "lrclib_id": 5}])
