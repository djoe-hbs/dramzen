from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_view, name="health"),
    path("series/", views.SeriesListCreateView.as_view(), name="series-list"),
    path("series/<int:pk>/", views.SeriesDetailView.as_view(), name="series-detail"),
    path(
        "series/<int:series_id>/characters/",
        views.SeriesCharacterListCreateView.as_view(),
        name="series-characters",
    ),
    path(
        "characters/<int:pk>/",
        views.CharacterDetailView.as_view(),
        name="character-detail",
    ),
    path(
        "characters/<int:pk>/regenerate-reference/",
        views.RegenerateCharacterReferenceView.as_view(),
        name="character-regenerate-ref",
    ),
    path(
        "series/<int:series_id>/episodes/generate/",
        views.GenerateNextEpisodeView.as_view(),
        name="generate-next-episode",
    ),
    path(
        "episodes/<int:pk>/",
        views.EpisodeDetailView.as_view(),
        name="episode-detail",
    ),
    path(
        "episodes/<int:pk>/approve/",
        views.ApproveEpisodeView.as_view(),
        name="episode-approve",
    ),
    path(
        "episodes/<int:pk>/resume/",
        views.ResumeEpisodeView.as_view(),
        name="episode-resume",
    ),
    path(
        "episodes/<int:pk>/status/",
        views.EpisodeStatusView.as_view(),
        name="episode-status",
    ),
    path(
        "episodes/<int:pk>/download/",
        views.EpisodeDownloadView.as_view(),
        name="episode-download",
    ),
    path(
        "episodes/<int:episode_id>/shots/",
        views.EpisodeShotListCreateView.as_view(),
        name="episode-shots",
    ),
    path("shots/<int:pk>/", views.ShotDetailView.as_view(), name="shot-detail"),
    path(
        "shots/<int:pk>/regenerate/",
        views.RegenerateShotView.as_view(),
        name="shot-regenerate",
    ),
]
