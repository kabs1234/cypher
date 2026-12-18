from dataclasses import dataclass, field

import requests
from django.test import SimpleTestCase

from annotations.lrclib import USER_AGENT, LrclibClient, LrclibUnavailable

RECORD = {
    "id": 42,
    "trackName": "DNA.",
    "artistName": "Kendrick Lamar",
    "albumName": "DAMN.",
    "duration": 185.6,
    "instrumental": False,
    "plainLyrics": "first line",
    "syncedLyrics": "[00:01.00] first line",
}


@dataclass
class FakeResponse:
    status_code: int
    payload: object = None

    def json(self) -> object:
        return self.payload


@dataclass
class FakeSession:
    responses: list
    calls: list = field(default_factory=list)

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append((url, kwargs))
        outcome = self.responses.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class LrclibClientTests(SimpleTestCase):
    def test_search_maps_records(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(200, [RECORD])]))

        records = client.search("dna kendrick")

        self.assertEqual(records[0].id, 42)
        self.assertEqual((records[0].track, records[0].artist, records[0].album), ("DNA.", "Kendrick Lamar", "DAMN."))
        self.assertEqual(records[0].duration_seconds, 186)

    def test_search_sends_user_agent_and_timeout(self) -> None:
        session = FakeSession([FakeResponse(200, [])])

        LrclibClient(session).search("x")

        _, kwargs = session.calls[0]
        self.assertEqual(kwargs["headers"]["User-Agent"], USER_AGENT)
        self.assertEqual(kwargs["timeout"], 10)

    def test_get_returns_none_on_404(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(404, {"message": "not found"})]))

        self.assertIsNone(client.get(1))

    def test_timeout_raises_unavailable(self) -> None:
        client = LrclibClient(FakeSession([requests.Timeout()]))

        with self.assertRaises(LrclibUnavailable):
            client.get(1)

    def test_server_error_raises_unavailable(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(503)]))

        with self.assertRaises(LrclibUnavailable):
            client.search("x")

    def test_missing_lyrics_become_empty_strings(self) -> None:
        record = {**RECORD, "plainLyrics": None, "syncedLyrics": None, "albumName": None}
        client = LrclibClient(FakeSession([FakeResponse(200, record)]))

        found = client.get(42)

        self.assertEqual((found.plain, found.synced, found.album), ("", "", ""))


class TidyNamesTests(SimpleTestCase):
    def record_named(self, track: str, album: str) -> dict:
        return {**RECORD, "trackName": track, "albumName": album}

    def test_leading_track_number_and_artist_prefix_are_removed(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(200, self.record_named("07 - Alright", "Kendrick Lamar - To Pimp A Butterfly"))]))

        found = client.get(42)

        self.assertEqual((found.track, found.album), ("Alright", "To Pimp A Butterfly"))

    def test_artist_prefix_in_track_title_is_removed(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(200, self.record_named("Kendrick Lamar - HUMBLE.", "DAMN."))]))

        self.assertEqual(client.get(42).track, "HUMBLE.")

    def test_titles_that_start_with_numbers_are_kept(self) -> None:
        client = LrclibClient(FakeSession([FakeResponse(200, self.record_named("99 Problems", "The Black Album"))]))

        self.assertEqual(client.get(42).track, "99 Problems")
