from django.db.models import Count, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Collection, CollectionItem
from .serializers import ONE_TARGET_MESSAGE, CollectionItemSerializer, CollectionSerializer, SavedInSerializer

DEFAULT_DELETE_MESSAGE = "The Favorites collection can't be deleted."
ITEM_KINDS = {"track": "track__isnull", "term": "term__isnull", "phrase": "phrase__isnull"}


class CollectionViewSet(viewsets.ModelViewSet):
    serializer_class = CollectionSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self) -> QuerySet[Collection]:
        return Collection.objects.filter(owner=self.request.user).annotate(item_count=Count("items"))

    def perform_create(self, serializer: CollectionSerializer) -> None:
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance: Collection) -> None:
        if instance.is_default:
            raise ValidationError(DEFAULT_DELETE_MESSAGE)
        instance.delete()


class CollectionItemViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = CollectionItemSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = []

    def get_collection(self) -> Collection:
        return get_object_or_404(Collection, pk=self.kwargs["collection_pk"], owner=self.request.user)

    @extend_schema(parameters=[OpenApiParameter("kind", OpenApiTypes.STR, enum=list(ITEM_KINDS))])
    def list(self, request: Request, *args: object, **kwargs: object) -> Response:
        return super().list(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[CollectionItem]:
        items = self.get_collection().items.select_related("track__album__artist", "term", "phrase__track", "phrase__term")
        kind = self.request.query_params.get("kind")
        if kind in ITEM_KINDS:
            items = items.filter(**{ITEM_KINDS[kind]: False})
        return items

    def get_serializer_context(self) -> dict:
        context = super().get_serializer_context()
        if "collection_pk" in self.kwargs:
            context["collection"] = self.get_collection()
        return context

    def perform_create(self, serializer: CollectionItemSerializer) -> None:
        serializer.save(collection=serializer.context["collection"])


class SavedInView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("track", OpenApiTypes.INT),
            OpenApiParameter("term", OpenApiTypes.INT),
            OpenApiParameter("phrase", OpenApiTypes.INT),
        ],
        responses={200: SavedInSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        target = {key: request.query_params[key] for key in ("track", "term", "phrase") if key in request.query_params}
        if len(target) != 1:
            return Response({"detail": ONE_TARGET_MESSAGE}, status=status.HTTP_400_BAD_REQUEST)
        items = CollectionItem.objects.filter(collection__owner=request.user, **target)
        return Response([{"collection": item.collection_id, "item": item.id} for item in items])
