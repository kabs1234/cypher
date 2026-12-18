import django_filters
from django.db.models import Count
from rest_framework import viewsets

from config.permissions import IsStaffOrReadOnly

from .models import Album, AnnotationStatus, Artist, Term, Track, TrackReference
from .serializers import (
    AlbumSerializer,
    ArtistSerializer,
    TermSerializer,
    TrackReferenceSerializer,
    TrackSerializer,
)


class TrackFilter(django_filters.FilterSet):
    artist = django_filters.NumberFilter(field_name="album__artist")
    annotation_status = django_filters.ChoiceFilter(choices=AnnotationStatus.choices)

    class Meta:
        model = Track
        fields = ["album", "artist", "annotation_status"]


class ArtistViewSet(viewsets.ModelViewSet):
    queryset = Artist.objects.all()
    serializer_class = ArtistSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]
    ordering_fields = ["name", "active_since"]


class AlbumViewSet(viewsets.ModelViewSet):
    queryset = Album.objects.select_related("artist")
    serializer_class = AlbumSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["artist"]
    search_fields = ["title", "artist__name"]
    ordering_fields = ["title", "release_year", "created_at"]


class TrackViewSet(viewsets.ModelViewSet):
    queryset = Track.objects.select_related("album__artist").annotate(reference_count=Count("references"))
    serializer_class = TrackSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_class = TrackFilter
    search_fields = ["title", "album__title", "album__artist__name"]
    ordering_fields = ["title", "created_at", "duration_seconds", "track_number"]


class TermViewSet(viewsets.ModelViewSet):
    queryset = Term.objects.all()
    serializer_class = TermSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["type", "status"]
    search_fields = ["name", "explanation"]
    ordering_fields = ["name", "created_at"]


class TrackReferenceViewSet(viewsets.ModelViewSet):
    queryset = TrackReference.objects.select_related("track", "term")
    serializer_class = TrackReferenceSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["track", "term"]
    ordering_fields = ["timestamp_seconds"]
