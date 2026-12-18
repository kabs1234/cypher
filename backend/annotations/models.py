from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from catalog.models import Term, TimeStampedModel, Track

PHRASE_NEEDS_CONTENT = "A phrase needs a note or a linked term."


class Lyrics(models.Model):
    track = models.OneToOneField(Track, on_delete=models.CASCADE, related_name="lyrics")
    synced_lrc = models.TextField(blank=True)
    plain_text = models.TextField(blank=True)
    is_instrumental = models.BooleanField(default=False)
    fetched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "lyrics"

    def __str__(self) -> str:
        return f"Lyrics for {self.track.title}"


class JobStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    DONE = "done", "Done"
    FAILED = "failed", "Failed"


ACTIVE_JOB_STATUSES = [JobStatus.QUEUED, JobStatus.RUNNING]


class GenerationStep(models.TextChoices):
    FULL = "full", "Full"
    TRANSLATION = "translation", "Translation"
    BREAKDOWN = "breakdown", "Breakdown"


class PhraseOrigin(models.TextChoices):
    TRANSLATION = "translation", "Translation"
    BREAKDOWN = "breakdown", "Breakdown"


class GenerationJob(models.Model):
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="jobs")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    step = models.CharField(max_length=12, choices=GenerationStep.choices, default=GenerationStep.FULL)
    status = models.CharField(max_length=10, choices=JobStatus.choices, default=JobStatus.QUEUED)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["track"],
                condition=models.Q(status__in=ACTIVE_JOB_STATUSES),
                name="one_active_job_per_track",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.track.title}: {self.status}"


class LineTranslation(models.Model):
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="line_translations")
    line_index = models.PositiveIntegerField()
    text = models.TextField()

    class Meta:
        ordering = ["track", "line_index"]
        constraints = [
            models.UniqueConstraint(fields=["track", "line_index"], name="unique_line_translation"),
        ]

    def __str__(self) -> str:
        return f"{self.track.title} #{self.line_index}"


class Phrase(TimeStampedModel):
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="phrases")
    line_index = models.PositiveIntegerField()
    seconds = models.PositiveIntegerField()
    original = models.CharField(max_length=120)
    translated = models.CharField(max_length=200, blank=True)
    note = models.CharField(max_length=300, blank=True)
    term = models.ForeignKey(Term, null=True, blank=True, on_delete=models.SET_NULL, related_name="phrases")
    origin = models.CharField(max_length=12, choices=PhraseOrigin.choices)

    class Meta:
        ordering = ["track", "line_index", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["track", "line_index", "original", "origin"], name="unique_phrase_per_line_origin"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.track.title} #{self.line_index}: {self.original}"

    def clean(self) -> None:
        if not self.note.strip() and self.term_id is None:
            raise ValidationError(PHRASE_NEEDS_CONTENT)


class Passage(TimeStampedModel):
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="passages")
    first_line = models.PositiveIntegerField()
    last_line = models.PositiveIntegerField()
    seconds = models.PositiveIntegerField()
    first_line_text = models.CharField(max_length=40)
    wordplay = models.TextField(blank=True)
    meaning = models.TextField()
    interpretation = models.TextField(blank=True)

    class Meta:
        ordering = ["track", "first_line"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(first_line__lte=models.F("last_line")), name="passage_first_not_after_last"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.track.title}: lines {self.first_line}-{self.last_line}"
