from dataclasses import dataclass, field

import requests
from django.test import SimpleTestCase

from annotations.generator import AnnotationItem, AnnotationSet
from annotations.lrclib import USER_AGENT
from annotations.sources import SourceChecker, keep_reachable_sources

LIVE = "https://en.wikipedia.org/wiki/Compton,_California"
DEAD = "https://en.wikipedia.org/wiki/Made_Up_Page_404"


@dataclass
class FakeResponse:
    status_code: int


@dataclass
class FakeSession:
    statuses: dict
    calls: list = field(default_factory=list)

    def head(self, url: str, **kwargs: object) -> FakeResponse:
        return self.answer("HEAD", url, kwargs)

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        return self.answer("GET", url, kwargs)

    def answer(self, method: str, url: str, kwargs: dict) -> FakeResponse:
        self.calls.append((method, url, kwargs))
        outcome = self.statuses[(method, url)]
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)


def make_item(sources: list[str]) -> AnnotationItem:
    return AnnotationItem(
        line_index=0,
        quote="Compton",
        term_name="Compton",
        term_type="place",
        explanation="A city.",
        explanation_ru="Город.",
        sources=sources,
        context_note="His hometown.",
    )


class SourceCheckerTests(SimpleTestCase):
    def test_page_that_opens_is_reachable(self) -> None:
        session = FakeSession({("HEAD", LIVE): 200})

        self.assertTrue(SourceChecker(session).is_reachable(LIVE))

    def test_missing_page_is_not_reachable(self) -> None:
        session = FakeSession({("HEAD", DEAD): 404})

        self.assertFalse(SourceChecker(session).is_reachable(DEAD))

    def test_head_refused_falls_back_to_get(self) -> None:
        session = FakeSession({("HEAD", LIVE): 405, ("GET", LIVE): 200})

        self.assertTrue(SourceChecker(session).is_reachable(LIVE))

    def test_network_error_is_not_reachable(self) -> None:
        session = FakeSession({("HEAD", LIVE): requests.ConnectionError()})

        self.assertFalse(SourceChecker(session).is_reachable(LIVE))

    def test_non_web_url_is_rejected_without_a_request(self) -> None:
        session = FakeSession({})

        self.assertFalse(SourceChecker(session).is_reachable("ftp://example.com/file"))
        self.assertEqual(session.calls, [])

    def test_each_url_is_checked_once(self) -> None:
        session = FakeSession({("HEAD", LIVE): 200})
        checker = SourceChecker(session)

        checker.is_reachable(LIVE)
        checker.is_reachable(LIVE)

        self.assertEqual(len(session.calls), 1)

    def test_requests_send_user_agent_and_timeout(self) -> None:
        session = FakeSession({("HEAD", LIVE): 200})

        SourceChecker(session).is_reachable(LIVE)

        _, _, kwargs = session.calls[0]
        self.assertEqual(kwargs["headers"]["User-Agent"], USER_AGENT)
        self.assertEqual(kwargs["timeout"], 5)
        self.assertTrue(kwargs["allow_redirects"])


class KeepReachableSourcesTests(SimpleTestCase):
    def test_dead_sources_are_removed_and_items_kept(self) -> None:
        session = FakeSession({("HEAD", LIVE): 200, ("HEAD", DEAD): 404})
        result = AnnotationSet(items=[make_item([LIVE, DEAD]), make_item([DEAD])])

        checked = keep_reachable_sources(result, SourceChecker(session))

        self.assertEqual([item.sources for item in checked.items], [[LIVE], []])
        self.assertEqual(result.items[0].sources, [LIVE, DEAD])
