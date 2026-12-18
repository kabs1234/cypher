from django.urls import path

from .views import GenerateView, LrclibSearchView, LyricsView, TrackImportView

urlpatterns = [
    path("tracks/import/", TrackImportView.as_view(), name="track-import"),
    path("tracks/<int:pk>/lyrics/", LyricsView.as_view(), name="track-lyrics"),
    path("tracks/<int:pk>/generate/", GenerateView.as_view(), name="track-generate"),
    path("lrclib/search/", LrclibSearchView.as_view(), name="lrclib-search"),
]
