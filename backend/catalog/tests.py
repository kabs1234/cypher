from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Album, Artist, Term, TermType, Track, TrackReference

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


class TrackReferenceApiTests(APITestCase):
    def setUp(self) -> None:
        self.client.force_authenticate(make_staff())
        artist = Artist.objects.create(name="Test Artist", active_since=2000)
        album = Album.objects.create(title="Test Album", release_year=2020, artist=artist)
        self.track = Track.objects.create(
            title="Song", album=album, track_number=1, duration_seconds=TRACK_DURATION_SECONDS
        )
        self.term = Term.objects.create(
            name="Compton", type=TermType.PLACE, explanation="A city.", sources="https://example.com"
        )

    def post_reference(self, timestamp_seconds: int):
        return self.client.post(
            "/api/references/",
            {
                "track": self.track.id,
                "term": self.term.id,
                "timestamp_seconds": timestamp_seconds,
                "context_note": "note",
            },
            format="json",
        )

    def test_create_returns_names_alongside_ids(self) -> None:
        response = self.post_reference(65)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["track"], self.track.id)
        self.assertEqual(response.data["track_title"], "Song")
        self.assertEqual(response.data["term_name"], "Compton")
        self.assertEqual(response.data["term_type"], "place")
        self.assertEqual(response.data["timestamp"], "1:05")

    def test_timestamp_equal_to_duration_is_accepted(self) -> None:
        response = self.post_reference(TRACK_DURATION_SECONDS)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_timestamp_past_duration_is_rejected(self) -> None:
        response = self.post_reference(TRACK_DURATION_SECONDS + 1)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("timestamp_seconds", response.data["errors"])

    def test_negative_timestamp_is_rejected(self) -> None:
        response = self.post_reference(-1)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("timestamp_seconds", response.data["errors"])

    def test_duplicate_reference_is_rejected(self) -> None:
        self.post_reference(30)

        response = self.post_reference(30)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_timestamp_past_duration_is_rejected(self) -> None:
        reference = TrackReference.objects.create(
            track=self.track, term=self.term, timestamp_seconds=10, context_note="note"
        )

        response = self.client.patch(
            f"/api/references/{reference.id}/", {"timestamp_seconds": 500}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_by_term(self) -> None:
        other_term = Term.objects.create(
            name="Fox News", type=TermType.BRAND, explanation="A channel.", sources="https://example.com"
        )
        TrackReference.objects.create(track=self.track, term=self.term, timestamp_seconds=10, context_note="a")
        TrackReference.objects.create(track=self.track, term=other_term, timestamp_seconds=20, context_note="b")

        response = self.client.get(f"/api/references/?term={other_term.id}")

        self.assertEqual([item["term_name"] for item in response.data["results"]], ["Fox News"])

    def test_reference_includes_term_detail(self) -> None:
        TrackReference.objects.create(track=self.track, term=self.term, timestamp_seconds=10, context_note="a")

        response = self.client.get(f"/api/references/?track={self.track.id}")

        self.assertEqual(response.data["results"][0]["term_detail"]["name"], "Compton")

    def test_reference_accepts_line_index_and_quote(self) -> None:
        response = self.client.post(
            "/api/references/",
            {
                "track": self.track.id,
                "term": self.term.id,
                "timestamp_seconds": 5,
                "context_note": "note",
                "line_index": 3,
                "quote": "Compton",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual((response.data["line_index"], response.data["quote"]), (3, "Compton"))

    def test_two_singles_without_track_numbers_coexist(self) -> None:
        album = self.track.album
        Track.objects.create(title="Single A", album=album, track_number=None, duration_seconds=90)
        Track.objects.create(title="Single B", album=album, track_number=None, duration_seconds=90)

        self.assertEqual(album.tracks.filter(track_number__isnull=True).count(), 2)

    def test_track_list_counts_references(self) -> None:
        TrackReference.objects.create(track=self.track, term=self.term, timestamp_seconds=10, context_note="a")

        response = self.client.get(f"/api/tracks/?album={self.track.album_id}")

        self.assertEqual(response.data["results"][0]["reference_count"], 1)

    def test_track_exposes_artist_and_annotation_status(self) -> None:
        response = self.client.get(f"/api/tracks/{self.track.id}/")

        self.assertEqual(response.data["artist_name"], "Test Artist")
        self.assertEqual(response.data["annotation_status"], "none")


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

    def test_staff_can_delete_reference(self) -> None:
        reference = TrackReference.objects.create(
            track=self.short_track, term=self.term, timestamp_seconds=5, context_note="a"
        )
        self.client.force_authenticate(make_staff())

        response = self.client.delete(f"/api/references/{reference.id}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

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
    def test_seed_marks_tracks_done_and_terms_ai_generated(self) -> None:
        call_command("seed", stdout=StringIO())

        album = Album.objects.get(title="DAMN.")
        self.assertEqual(album.tracks.count(), 14)
        self.assertGreater(TrackReference.objects.count(), 0)
        self.assertFalse(Term.objects.exclude(status="ai_generated").exists())
        self.assertFalse(Track.objects.exclude(annotation_status="done").exists())

    def test_seed_skips_when_database_has_data(self) -> None:
        Artist.objects.create(name="Existing Artist", active_since=1990)

        call_command("seed", stdout=StringIO())

        self.assertFalse(Album.objects.exists())
