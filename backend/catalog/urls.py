from rest_framework.routers import DefaultRouter

from .views import AlbumViewSet, ArtistViewSet, TermViewSet, TrackViewSet

router = DefaultRouter()
router.register("artists", ArtistViewSet)
router.register("albums", AlbumViewSet)
router.register("tracks", TrackViewSet)
router.register("terms", TermViewSet)

urlpatterns = router.urls
