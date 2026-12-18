from django.contrib import admin

from .models import GenerationJob, LineTranslation, Passage, Phrase


@admin.register(LineTranslation)
class LineTranslationAdmin(admin.ModelAdmin):
    list_display = ["track", "line_index", "text"]
    list_filter = ["track__album"]
    search_fields = ["track__title", "text"]


@admin.register(Phrase)
class PhraseAdmin(admin.ModelAdmin):
    list_display = ["track", "line_index", "original", "translated", "origin", "term"]
    list_filter = ["origin", "track__album"]
    search_fields = ["original", "translated", "note", "track__title"]


@admin.register(Passage)
class PassageAdmin(admin.ModelAdmin):
    list_display = ["track", "first_line", "last_line", "first_line_text"]
    list_filter = ["track__album"]
    search_fields = ["track__title", "wordplay", "meaning", "interpretation"]


@admin.register(GenerationJob)
class GenerationJobAdmin(admin.ModelAdmin):
    list_display = ["track", "step", "status", "created_at", "finished_at"]
    list_filter = ["step", "status"]
