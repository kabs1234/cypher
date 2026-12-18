from django.contrib import admin

from .models import Collection, CollectionItem, UnclearMark


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "is_default"]
    search_fields = ["name", "owner__username"]


@admin.register(CollectionItem)
class CollectionItemAdmin(admin.ModelAdmin):
    list_display = ["collection", "track", "term", "phrase", "added_at"]


@admin.register(UnclearMark)
class UnclearMarkAdmin(admin.ModelAdmin):
    list_display = ["passage", "user", "created_at"]
    list_filter = ["passage__track__album"]
