from django.db.models import Count, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from config.permissions import IsStaffOrReadOnly
from library.models import UnclearMark

from .models import LineTranslation, Passage, Phrase
from .reading_serializers import (
    LineTranslationSerializer,
    NeedsReviewSerializer,
    PassageSerializer,
    PhraseSerializer,
)


class ReadEditDeleteViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsStaffOrReadOnly]
    http_method_names = ["get", "patch", "delete", "put", "head", "options"]


class LineTranslationViewSet(ReadEditDeleteViewSet):
    queryset = LineTranslation.objects.all()
    serializer_class = LineTranslationSerializer
    filterset_fields = ["track"]
    ordering_fields = ["line_index"]
    http_method_names = ["get", "patch", "delete", "head", "options"]


class PhraseViewSet(ReadEditDeleteViewSet):
    queryset = Phrase.objects.select_related("term", "track")
    serializer_class = PhraseSerializer
    filterset_fields = ["track", "term"]
    ordering_fields = ["line_index", "seconds"]
    http_method_names = ["get", "patch", "delete", "head", "options"]


class PassageViewSet(ReadEditDeleteViewSet):
    queryset = Passage.objects.all()
    serializer_class = PassageSerializer
    filterset_fields = ["track"]
    ordering_fields = ["first_line", "seconds"]

    def get_permissions(self) -> list:
        if self.action == "unclear":
            return [IsAuthenticated()]
        if self.action == "needs_review":
            return [IsAdminUser()]
        return super().get_permissions()

    def get_queryset(self) -> QuerySet[Passage]:
        if self.action == "needs_review":
            return (
                Passage.objects.select_related("track__album")
                .annotate(unclear_count=Count("unclear_marks"))
                .filter(unclear_count__gt=0)
                .order_by("-unclear_count", "track__title", "first_line")
            )
        return super().get_queryset()

    def update(self, request: Request, *args: object, **kwargs: object) -> Response:
        if not kwargs.get("partial"):
            return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
        return super().update(request, *args, **kwargs)

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["put", "delete"])
    def unclear(self, request: Request, pk: str) -> Response:
        passage = self.get_object()
        if request.method == "PUT":
            UnclearMark.objects.get_or_create(user=request.user, passage=passage)
        else:
            UnclearMark.objects.filter(user=request.user, passage=passage).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={200: NeedsReviewSerializer(many=True)})
    @action(detail=False, methods=["get"], url_path="needs-review", serializer_class=NeedsReviewSerializer)
    def needs_review(self, request: Request) -> Response:
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        return self.get_paginated_response(self.get_serializer(page, many=True).data)
