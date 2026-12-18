from django.urls import path
from rest_framework.routers import SimpleRouter

from .reading_views import LineTranslationViewSet, PassageViewSet, PhraseViewSet
from .views import GenerateView, LrclibSearchView, LyricsView, RegenerationImpactView, TrackImportView

router = SimpleRouter()
router.register("line-translations", LineTranslationViewSet)
router.register("phrases", PhraseViewSet)
router.register("passages", PassageViewSet)

urlpatterns = [
    *router.urls,
    path("tracks/import/", TrackImportView.as_view(), name="track-import"),
    path("tracks/<int:pk>/lyrics/", LyricsView.as_view(), name="track-lyrics"),
    path("tracks/<int:pk>/generate/", GenerateView.as_view(), name="track-generate"),
    path("tracks/<int:pk>/regeneration-impact/", RegenerationImpactView.as_view(), name="track-regeneration-impact"),
    path("lrclib/search/", LrclibSearchView.as_view(), name="lrclib-search"),
]
