from django.conf import settings
from django.core.files.base import ContentFile
from django.db.models import Max
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from .gpu_client import get_gpu_client
from .models import Character, Episode, Series, Shot
from .serializers import (
    CharacterSerializer,
    EpisodeDetailSerializer,
    SeriesDetailSerializer,
    SeriesListSerializer,
    ShotSerializer,
    compute_episode_progress,
)
from .tasks import (
    approve_episode_script,
    regenerate_shot_task,
    resume_episode_pipeline,
    start_episode_generation,
)


@api_view(["GET"])
def health_view(request):
    gpu_url = getattr(settings, "GPU_SERVER_URL", "").strip()
    return Response(
        {
            "status": "ok",
            "mode": "gpu" if gpu_url else "mock",
            "gpu_server_configured": bool(gpu_url),
        }
    )


class SeriesListCreateView(generics.ListCreateAPIView):
    queryset = Series.objects.prefetch_related("characters", "episodes").all()

    def get_serializer_class(self):
        return SeriesListSerializer


class SeriesDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Series.objects.prefetch_related("characters", "episodes__shots").all()
    serializer_class = SeriesDetailSerializer


class SeriesCharacterListCreateView(generics.ListCreateAPIView):
    serializer_class = CharacterSerializer

    def get_queryset(self):
        return Character.objects.filter(series_id=self.kwargs["series_id"]).order_by("id")

    def perform_create(self, serializer):
        series = get_object_or_404(Series, pk=self.kwargs["series_id"])
        serializer.save(series=series)


class CharacterDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Character.objects.all()
    serializer_class = CharacterSerializer


class RegenerateCharacterReferenceView(APIView):
    def post(self, request, pk: int):
        char = get_object_or_404(Character.objects.select_related("series"), pk=pk)
        client = get_gpu_client()
        png_bytes = client.generate_character_reference(
            char.name, char.look_description, char.series.premise
        )
        char.reference_image.save(
            f"char_{char.id}.png", ContentFile(png_bytes), save=True
        )
        return Response(CharacterSerializer(char, context={"request": request}).data)


class GenerateNextEpisodeView(APIView):
    def post(self, request, series_id: int):
        series = get_object_or_404(Series, pk=series_id)
        max_num = series.episodes.aggregate(max_num=Max("number"))["max_num"] or 0
        episode = Episode.objects.create(
            series=series,
            number=max_num + 1,
            status=Episode.Status.PENDING,
        )
        task_id = start_episode_generation(episode)
        episode.refresh_from_db()
        data = EpisodeDetailSerializer(episode, context={"request": request}).data
        data["task_id"] = task_id
        return Response(data, status=status.HTTP_202_ACCEPTED)


class EpisodeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Episode.objects.select_related("series").prefetch_related(
        "shots__characters"
    )
    serializer_class = EpisodeDetailSerializer


class EpisodeShotListCreateView(generics.ListCreateAPIView):
    serializer_class = ShotSerializer

    def get_queryset(self):
        return (
            Shot.objects.filter(episode_id=self.kwargs["episode_id"])
            .prefetch_related("characters")
            .order_by("order")
        )

    def perform_create(self, serializer):
        episode = get_object_or_404(Episode, pk=self.kwargs["episode_id"])
        serializer.save(episode=episode)


class ShotDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Shot.objects.prefetch_related("characters").all()
    serializer_class = ShotSerializer


class ApproveEpisodeView(APIView):
    def post(self, request, pk: int):
        episode = get_object_or_404(Episode.objects.prefetch_related("shots"), pk=pk)
        if episode.status not in (Episode.Status.REVIEW, Episode.Status.FAILED):
            return Response(
                {
                    "detail": (
                        f"Episode is in '{episode.status}' state and cannot be approved right now."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Allow optional inline script/title updates on approval
        if "title" in request.data:
            episode.title = request.data["title"]
        if "script" in request.data:
            episode.script = request.data["script"]
        episode.save(update_fields=["title", "script", "updated_at"])

        if not episode.shots.exists():
            return Response(
                {"detail": "Episode must have at least one shot before approval."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        task_id = approve_episode_script(episode)
        episode.refresh_from_db()
        data = EpisodeDetailSerializer(episode, context={"request": request}).data
        data["task_id"] = task_id
        return Response(data, status=status.HTTP_202_ACCEPTED)


class ResumeEpisodeView(APIView):
    def post(self, request, pk: int):
        episode = get_object_or_404(Episode.objects.prefetch_related("shots"), pk=pk)
        task_id = resume_episode_pipeline(episode)
        episode.refresh_from_db()
        data = EpisodeDetailSerializer(episode, context={"request": request}).data
        data["task_id"] = task_id
        return Response(data, status=status.HTTP_202_ACCEPTED)


class EpisodeStatusView(APIView):
    def get(self, request, pk: int):
        episode = get_object_or_404(Episode.objects.prefetch_related("shots"), pk=pk)
        progress = compute_episode_progress(episode)
        final_video_url = (
            request.build_absolute_uri(episode.final_video.url)
            if episode.final_video
            else None
        )
        return Response(
            {
                "id": episode.id,
                "number": episode.number,
                "title": episode.title,
                "status": episode.status,
                "error_message": episode.error_message,
                "progress": progress,
                "final_video": final_video_url,
                "shots": [
                    {
                        "id": s.id,
                        "order": s.order,
                        "scene_id": s.scene_id,
                        "status": s.status,
                        "error_message": s.error_message,
                    }
                    for s in episode.shots.order_by("order")
                ],
            }
        )


class EpisodeDownloadView(APIView):
    def get(self, request, pk: int):
        episode = get_object_or_404(Episode, pk=pk)
        if not episode.final_video:
            return Response(
                {"detail": "Final video is not available yet."},
                status=status.HTTP_404_NOT_FOUND,
            )
        filename = f"dramzen_s{episode.series_id}_ep{episode.number}.mp4"
        return FileResponse(
            episode.final_video.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type="video/mp4",
        )


class RegenerateShotView(APIView):
    def post(self, request, pk: int):
        shot = get_object_or_404(Shot, pk=pk)
        if "prompt" in request.data and isinstance(request.data["prompt"], str):
            shot.prompt = request.data["prompt"]
            shot.save(update_fields=["prompt", "updated_at"])

        regenerate_keyframe = bool(request.data.get("regenerate_keyframe", True))
        async_res = regenerate_shot_task.delay(
            shot.id, regenerate_keyframe=regenerate_keyframe
        )
        shot.refresh_from_db()
        data = ShotSerializer(shot, context={"request": request}).data
        data["task_id"] = async_res.id or ""
        return Response(data, status=status.HTTP_202_ACCEPTED)
