import json
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from annotations.models import GenerationJob, JobStatus, Passage, Phrase

from .management.commands.seed import load_album_file

from .models import Album, AnnotationStatus, Artist, Term, TermType, Track

TRACK_DURATION_SECONDS = 120


def make_staff() -> User:
    return User.objects.create_user("editor", password="pw-123456!", is_staff=True)


class ApiFoundationTests(APITestCase):
    def test_lists_are_paginated(self) -> None:
        response = self.client.get("/api/terms/")

        self.assertEqual(set(response.data), {"count", "next", "previous", "results"})

    def test_validation_error_shape(self) -> None:
        self.client.force_authenticate(make_staff())

        response = self.client.post("/api/terms/", {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["detail"], "Invalid input.")
        self.assertIn("name", response.data["errors"])

    def test_not_found_shape(self) -> None:
        response = self.client.get("/api/terms/999999/")

        self.assertEqual(set(response.data), {"detail"})


class TrackApiTests(APITestCase):
    def setUp(self) -> None:
        self.client.force_authenticate(make_staff())
        artist = Artist.objects.create(name="Test Artist", active_since=2000)
        album = Album.objects.create(title="Test Album", release_year=2020, artist=artist)
        self.track = Track.objects.create(
            title="Song", album=album, track_number=1, duration_seconds=TRACK_DURATION_SECONDS
        )

    def test_two_singles_without_track_numbers_coexist(self) -> None:
        album = self.track.album
        Track.objects.create(title="Single A", album=album, track_number=None, duration_seconds=90)
        Track.objects.create(title="Single B", album=album, track_number=None, duration_seconds=90)

        self.assertEqual(album.tracks.filter(track_number__isnull=True).count(), 2)

    def test_track_list_counts_passages(self) -> None:
        Passage.objects.create(track=self.track, first_line=0, last_line=1, seconds=1, first_line_text="a", meaning="…")

        response = self.client.get(f"/api/tracks/?album={self.track.album_id}")

        self.assertEqual(response.data["results"][0]["passage_count"], 1)
        self.assertNotIn("reference_count", response.data["results"][0])

    def test_track_exposes_artist_and_both_statuses(self) -> None:
        response = self.client.get(f"/api/tracks/{self.track.id}/")

        self.assertEqual(response.data["artist_name"], "Test Artist")
        self.assertEqual((response.data["translation_status"], response.data["breakdown_status"]), ("none", "none"))
        self.assertNotIn("annotation_status", response.data)
        self.assertIsNone(response.data["generation_error"])

    def test_track_shows_generation_error_when_a_step_failed(self) -> None:
        GenerationJob.objects.create(track=self.track, status=JobStatus.FAILED, error="translation: quota")
        Track.objects.filter(pk=self.track.pk).update(translation_status=AnnotationStatus.FAILED)

        response = self.client.get(f"/api/tracks/{self.track.id}/")

        self.assertEqual(response.data["generation_error"], "translation: quota")

    def test_generation_error_is_hidden_from_non_staff(self) -> None:
        GenerationJob.objects.create(track=self.track, status=JobStatus.FAILED, error="translation: quota")
        Track.objects.filter(pk=self.track.pk).update(translation_status=AnnotationStatus.FAILED)
        self.client.force_authenticate(None)

        response = self.client.get(f"/api/tracks/{self.track.id}/")

        self.assertIsNone(response.data["generation_error"])
        self.assertEqual(response.data["translation_status"], "failed")

    def test_tracks_filter_by_breakdown_status(self) -> None:
        Track.objects.filter(pk=self.track.pk).update(breakdown_status=AnnotationStatus.DONE)
        Track.objects.create(title="Other", album=self.track.album, track_number=2, duration_seconds=90)

        response = self.client.get("/api/tracks/?breakdown_status=done")

        self.assertEqual([item["title"] for item in response.data["results"]], ["Song"])

    def test_references_endpoint_is_gone(self) -> None:
        self.assertEqual(self.client.get("/api/references/").status_code, status.HTTP_404_NOT_FOUND)


class TermApiTests(APITestCase):
    def setUp(self) -> None:
        self.client.force_authenticate(make_staff())

    def test_new_term_defaults_to_ai_generated(self) -> None:
        response = self.client.post(
            "/api/terms/",
            {"name": "Compton", "type": "place", "explanation": "A city.", "sources": "https://example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "ai_generated")

    def test_filter_by_type_and_status(self) -> None:
        Term.objects.create(name="Compton", type=TermType.PLACE, explanation="x", sources="https://a.example")
        Term.objects.create(name="Fox News", type=TermType.BRAND, explanation="x", sources="https://b.example")

        response = self.client.get("/api/terms/?type=place&status=ai_generated")

        self.assertEqual([item["name"] for item in response.data["results"]], ["Compton"])

    def test_invalid_type_filter_is_rejected(self) -> None:
        response = self.client.get("/api/terms/?type=not-a-type")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_term_returns_404(self) -> None:
        response = self.client.get("/api/terms/999999/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CatalogPermissionTests(APITestCase):
    def setUp(self) -> None:
        artist = Artist.objects.create(name="Kendrick Lamar", active_since=2003)
        other_artist = Artist.objects.create(name="Jay Rock", active_since=2005)
        album = Album.objects.create(title="DAMN.", release_year=2017, artist=artist)
        other_album = Album.objects.create(title="Redemption", release_year=2018, artist=other_artist)
        self.short_track = Track.objects.create(title="DNA.", album=album, track_number=2, duration_seconds=185)
        self.long_track = Track.objects.create(title="FEAR.", album=album, track_number=12, duration_seconds=460)
        Track.objects.create(title="Win", album=other_album, track_number=1, duration_seconds=190)
        self.artist = artist
        self.term = Term.objects.create(name="Compton", type=TermType.PLACE, explanation="A city.", sources="x")
        Term.objects.create(name="Fox News", type=TermType.BRAND, explanation="A channel.", sources="x")

    def test_guest_cannot_create_term(self) -> None:
        response = self.client.post("/api/terms/", {"name": "X"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_regular_user_cannot_edit_term(self) -> None:
        self.client.force_authenticate(User.objects.create_user("listener", password="pw-123456!"))

        response = self.client.patch(f"/api/terms/{self.term.id}/", {"status": "reviewed"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_mark_term_reviewed(self) -> None:
        self.client.force_authenticate(make_staff())

        response = self.client.patch(f"/api/terms/{self.term.id}/", {"status": "reviewed"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "reviewed")

    def test_terms_search(self) -> None:
        response = self.client.get("/api/terms/?search=comp")

        self.assertEqual([item["name"] for item in response.data["results"]], ["Compton"])

    def test_tracks_ordering_by_duration_descending(self) -> None:
        response = self.client.get("/api/tracks/?ordering=-duration_seconds")

        durations = [item["duration_seconds"] for item in response.data["results"]]
        self.assertEqual(durations, sorted(durations, reverse=True))

    def test_tracks_filter_by_artist(self) -> None:
        response = self.client.get(f"/api/tracks/?artist={self.artist.id}")

        self.assertEqual({item["title"] for item in response.data["results"]}, {"DNA.", "FEAR."})

    def test_tracks_search_by_artist_name(self) -> None:
        response = self.client.get("/api/tracks/?search=jay rock")

        self.assertEqual([item["title"] for item in response.data["results"]], ["Win"])


class SeedCommandTests(TestCase):
    def test_seed_loads_tracks_and_ai_generated_terms(self) -> None:
        call_command("seed", stdout=StringIO())

        album = Album.objects.get(title="DAMN.")
        self.assertEqual(album.tracks.count(), 14)
        self.assertFalse(Term.objects.exclude(status="ai_generated").exists())
        self.assertFalse(Track.objects.filter(breakdown_status="done").exclude(passages__isnull=False).exists())

    def test_seed_skips_when_database_has_data(self) -> None:
        Artist.objects.create(name="Existing Artist", active_since=1990)

        call_command("seed", stdout=StringIO())

        self.assertFalse(Album.objects.exists())


SEED_ALBUM = {
    "artist": {"name": "Jay-Z", "city_region": "Brooklyn", "active_since": 1986, "bio": ""},
    "album": {"title": "The Blueprint", "release_year": 2001, "overview_status": "ai_generated", "overview": ""},
    "tracks": [{"track_number": 12, "title": "Renegade", "duration_seconds": 337, "lrclib_id": 999001}],
    "terms": [
        {
            "name": "Marcy Projects",
            "type": "place",
            "explanation": "Public housing in Brooklyn.",
            "explanation_ru": "Социальное жильё в Бруклине.",
            "sources": ["https://en.wikipedia.org/wiki/Marcy_Houses"],
            "notes": "",
        }
    ],
    "passages": [
        {
            "track_number": 12,
            "first_line": 0,
            "last_line": 2,
            "seconds": 3,
            "first_line_text": "The renegade, you been afraid I",
            "wordplay": "«pop culture» → «pop toasters»",
            "meaning": "Смысл.",
            "interpretation": "",
        }
    ],
    "phrases": [
        {
            "track_number": 12,
            "line_index": 4,
            "seconds": 21,
            "original": "Marcy",
            "translated": "",
            "note": "Его район.",
            "term": "Marcy Projects",
            "origin": "breakdown",
        }
    ],
}


class SeedFileTests(TestCase):
    def load(self, data: dict) -> Album:
        with tempfile.TemporaryDirectory() as directory:
            seed_file = Path(directory) / "album.json"
            seed_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return load_album_file(seed_file)

    def test_seed_loads_passages_and_phrases(self) -> None:
        album = self.load(SEED_ALBUM)

        track = album.tracks.get()
        phrase = Phrase.objects.get()
        self.assertEqual(Passage.objects.get().wordplay, "«pop culture» → «pop toasters»")
        self.assertEqual((phrase.term.name, phrase.track, phrase.seconds), ("Marcy Projects", track, 21))
        self.assertEqual((track.translation_status, track.breakdown_status), ("none", "done"))

    def test_seed_leaves_tracks_without_breakdowns_at_none(self) -> None:
        album = self.load({**SEED_ALBUM, "passages": [], "phrases": []})

        self.assertEqual(album.tracks.get().breakdown_status, "none")

    def test_seed_marks_phrase_notes_alone_as_no_breakdown(self) -> None:
        album = self.load({**SEED_ALBUM, "passages": []})

        self.assertEqual(album.tracks.get().breakdown_status, "none")

    def test_seed_runs_full_clean_on_phrases(self) -> None:
        broken = {**SEED_ALBUM, "phrases": [{**SEED_ALBUM["phrases"][0], "note": "", "term": None}]}

        with self.assertRaises(ValidationError):
            self.load(broken)
