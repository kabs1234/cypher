from typing import Protocol

import requests

from .generator import AnnotationSet
from .lrclib import USER_AGENT

TIMEOUT_SECONDS = 5
HTTP_METHOD_NOT_ALLOWED = 405
HTTP_FIRST_ERROR = 400
WEB_SCHEMES = ("http://", "https://")


class HttpSession(Protocol):
    def head(self, url: str, **kwargs: object) -> requests.Response: ...

    def get(self, url: str, **kwargs: object) -> requests.Response: ...


class ReachabilityChecker(Protocol):
    def is_reachable(self, url: str) -> bool: ...


class SourceChecker:
    def __init__(self, session: HttpSession | None = None) -> None:
        self.session = session or requests.Session()
        self.known: dict[str, bool] = {}

    def is_reachable(self, url: str) -> bool:
        if url not in self.known:
            self.known[url] = url.startswith(WEB_SCHEMES) and self.opens(url)
        return self.known[url]

    def opens(self, url: str) -> bool:
        options = {"headers": {"User-Agent": USER_AGENT}, "timeout": TIMEOUT_SECONDS, "allow_redirects": True}
        try:
            response = self.session.head(url, **options)
            if response.status_code == HTTP_METHOD_NOT_ALLOWED:
                response = self.session.get(url, **options)
        except requests.RequestException:
            return False
        return response.status_code < HTTP_FIRST_ERROR


def keep_reachable_sources(result: AnnotationSet, checker: ReachabilityChecker) -> AnnotationSet:
    items = [
        item.model_copy(update={"sources": [url for url in item.sources if checker.is_reachable(url.strip())]})
        for item in result.items
    ]
    return AnnotationSet(items=items)


def get_source_checker() -> SourceChecker:
    return SourceChecker()
