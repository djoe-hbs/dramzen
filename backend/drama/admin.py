from django.contrib import admin
from .models import Character, Episode, Series, Shot


@admin.register(Series)
class SeriesAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "created_at")


@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "series", "created_at")


@admin.register(Episode)
class EpisodeAdmin(admin.ModelAdmin):
    list_display = ("id", "series", "number", "title", "status", "updated_at")


@admin.register(Shot)
class ShotAdmin(admin.ModelAdmin):
    list_display = ("id", "episode", "order", "scene_id", "status")
