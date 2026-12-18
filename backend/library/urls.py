from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CollectionItemViewSet, CollectionViewSet, SavedInView

router = DefaultRouter()
router.register("collections", CollectionViewSet, basename="collection")

item_list = CollectionItemViewSet.as_view({"get": "list", "post": "create"})
item_detail = CollectionItemViewSet.as_view({"delete": "destroy"})

urlpatterns = [
    *router.urls,
    path("collections/<int:collection_pk>/items/", item_list, name="collection-items"),
    path("collections/<int:collection_pk>/items/<int:pk>/", item_detail, name="collection-item-detail"),
    path("saved/", SavedInView.as_view(), name="saved-in"),
]
