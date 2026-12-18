from django.db import models


class ContentStatus(models.TextChoices):
    AI_GENERATED = "ai_generated", "AI-generated"
    REVIEWED = "reviewed", "Reviewed"


class AnnotationStatus(models.TextChoices):
    NONE = "none", "None"
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    DONE = "done", "Done"
    FAILED = "failed", "Failed"


class TermType(models.TextChoices):
    SLANG = "slang", "Slang"
    PERSON = "person", "Person"
    PLACE = "place", "Place"
    EVENT = "event", "Event"
    BRAND = "brand", "Brand"
    RELIGION = "religion", "Religion"
    OTHER = "other", "Other"


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Artist(TimeStampedModel):
    name = models.CharField(max_length=200, unique=True)
    city_region = models.CharField(max_length=200, blank=True)
    active_since = models.PositiveSmallIntegerField(null=True, blank=True)
    bio = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Album(TimeStampedModel):
    title = models.CharField(max_length=200)
    release_year = models.PositiveSmallIntegerField(null=True, blank=True)
    artist = models.ForeignKey(Artist, on_delete=models.CASCADE, related_name="albums")
    overview = models.TextField(blank=True)
    overview_status = models.CharField(
        max_length=12, choices=ContentStatus.choices, default=ContentStatus.AI_GENERATED
    )

    class Meta:
        ordering = ["artist__name", "release_year"]
        constraints = [
            models.UniqueConstraint(fields=["artist", "title"], name="unique_album_title_per_artist"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.release_year})"


class Track(TimeStampedModel):
    title = models.CharField(max_length=200)
    album = models.ForeignKey(Album, on_delete=models.CASCADE, related_name="tracks")
    track_number = models.PositiveSmallIntegerField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField()
    lrclib_id = models.PositiveIntegerField(null=True, blank=True, unique=True)
    translation_status = models.CharField(
        max_length=10, choices=AnnotationStatus.choices, default=AnnotationStatus.NONE
    )
    breakdown_status = models.CharField(
        max_length=10, choices=AnnotationStatus.choices, default=AnnotationStatus.NONE
    )

    class Meta:
        ordering = ["album", "track_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["album", "track_number"],
                condition=models.Q(track_number__isnull=False),
                name="unique_track_number_per_album",
            ),
        ]

    def __str__(self) -> str:
        return self.title if self.track_number is None else f"{self.track_number}. {self.title}"


class Term(TimeStampedModel):
    name = models.CharField(max_length=200, unique=True)
    type = models.CharField(max_length=10, choices=TermType.choices)
    explanation = models.TextField()
    explanation_ru = models.TextField(blank=True)
    sources = models.TextField()
    status = models.CharField(
        max_length=12, choices=ContentStatus.choices, default=ContentStatus.AI_GENERATED
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.type})"
