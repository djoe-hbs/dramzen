import logging
import tempfile
from pathlib import Path
from typing import Any

from celery import chain, shared_task
from django.core.files.base import ContentFile
from django.db import transaction

from .gpu_client import get_gpu_client
from .media_utils import extract_last_frame, stitch_clips
from .models import Character, Episode, Shot

logger = logging.getLogger(__name__)


def build_story_bible(episode: Episode) -> dict[str, Any]:
    series = episode.series
    return {
        "series_id": series.id,
        "series_title": series.title,
        "premise": series.premise,
        "summary": series.summary,
        "open_threads": series.open_threads or [],
        "episode_number": episode.number,
        "characters": [
            {
                "id": char.id,
                "name": char.name,
                "look_description": char.look_description,
            }
            for char in series.characters.all().order_by("id")
        ],
    }


def _read_field_bytes(file_field) -> bytes:
    with file_field.open("rb") as f:
        return f.read()


def _get_or_create_character(
    series, name: str, look_description: str = "", client=None, generate_ref: bool = True
) -> Character:
    clean_name = name.strip()
    existing = series.characters.filter(name__iexact=clean_name).first()
    if existing:
        if generate_ref and not existing.reference_image and client is not None:
            png = client.generate_character_reference(
                existing.name, existing.look_description, series.premise
            )
            existing.reference_image.save(
                f"char_{existing.id}.png", ContentFile(png), save=True
            )
        return existing

    char = Character.objects.create(
        series=series,
        name=clean_name,
        look_description=look_description or f"Character {clean_name} in {series.title}",
    )
    if generate_ref and client is not None:
        png = client.generate_character_reference(
            char.name, char.look_description, series.premise
        )
        char.reference_image.save(f"char_{char.id}.png", ContentFile(png), save=True)
    return char


def _mark_episode_failed(episode: Episode, exc: Exception) -> None:
    logger.exception("Pipeline step failed for episode %s", episode.id)
    episode.status = Episode.Status.FAILED
    episode.error_message = str(exc)
    episode.save(update_fields=["status", "error_message", "updated_at"])


def _stitch_episode_file(episode: Episode) -> None:
    shots = list(episode.shots.order_by("order"))
    clip_paths = [s.clip.path for s in shots if s.clip]
    if len(clip_paths) != len(shots) or not clip_paths:
        raise RuntimeError("Cannot stitch episode: one or more shots are missing clips.")

    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / f"episode_{episode.number}_final.mp4"
        stitch_clips(clip_paths, out_path)
        episode.final_video.save(
            f"episode_{episode.number}_final.mp4",
            ContentFile(out_path.read_bytes()),
            save=False,
        )


@shared_task(bind=True)
def generate_script_task(self, episode_id: int) -> int:
    episode = Episode.objects.select_related("series").get(pk=episode_id)
    try:
        episode.status = Episode.Status.SCRIPTING
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])

        client = get_gpu_client()
        story_bible = build_story_bible(episode)
        result = client.generate_script(story_bible)

        with transaction.atomic():
            episode.title = result.get("title") or f"Episode {episode.number}"
            episode.script = result.get("script") or ""
            episode.shots.all().delete()

            # Pre-register any new characters suggested by the script generator
            new_char_looks = {
                c["name"].strip().lower(): c.get("look_description", "")
                for c in result.get("new_characters", [])
                if c.get("name")
            }

            raw_shots = result.get("shots") or []
            for idx, item in enumerate(raw_shots, start=1):
                shot = Shot.objects.create(
                    episode=episode,
                    order=int(item.get("order") or idx),
                    scene_id=str(item.get("scene_id") or f"S{idx}"),
                    prompt=str(item.get("prompt") or ""),
                    status=Shot.Status.PENDING,
                )
                for char_name in item.get("characters") or []:
                    if not str(char_name).strip():
                        continue
                    look = new_char_looks.get(str(char_name).strip().lower(), "")
                    char = _get_or_create_character(
                        episode.series,
                        str(char_name),
                        look_description=look,
                        client=None,
                        generate_ref=False,
                    )
                    shot.characters.add(char)

            episode.status = Episode.Status.REVIEW
            episode.save(update_fields=["title", "script", "status", "updated_at"])

        return episode.id
    except Exception as exc:
        _mark_episode_failed(episode, exc)
        raise


@shared_task(bind=True)
def generate_keyframes_task(self, episode_id: int) -> int:
    episode = Episode.objects.select_related("series").get(pk=episode_id)
    try:
        episode.status = Episode.Status.KEYFRAMING
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])

        client = get_gpu_client()

        # Ensure every character referenced in this episode has a reference image
        for char in Character.objects.filter(series=episode.series):
            if not char.reference_image:
                png = client.generate_character_reference(
                    char.name, char.look_description, episode.series.premise
                )
                char.reference_image.save(
                    f"char_{char.id}.png", ContentFile(png), save=True
                )

        shots = episode.shots.prefetch_related("characters").order_by("order")
        for shot in shots:
            # Resumable: never redo shots whose keyframe already succeeded
            if shot.keyframe and shot.status in (
                Shot.Status.KEYFRAME_DONE,
                Shot.Status.ANIMATING,
                Shot.Status.COMPLETED,
            ):
                continue

            shot.status = Shot.Status.KEYFRAMING
            shot.error_message = ""
            shot.save(update_fields=["status", "error_message", "updated_at"])

            try:
                ref_images = [
                    {
                        "name": char.name,
                        "image_bytes": _read_field_bytes(char.reference_image),
                    }
                    for char in shot.characters.all()
                    if char.reference_image
                ]
                png_bytes = client.generate_keyframe(
                    prompt=shot.prompt,
                    reference_images=ref_images,
                )
                shot.keyframe.save(
                    f"shot_{shot.id}_keyframe.png", ContentFile(png_bytes), save=False
                )
                shot.status = Shot.Status.KEYFRAME_DONE
                shot.save(update_fields=["keyframe", "status", "updated_at"])
            except Exception as shot_exc:
                shot.status = Shot.Status.FAILED
                shot.error_message = str(shot_exc)
                shot.save(update_fields=["status", "error_message", "updated_at"])
                raise

        return episode.id
    except Exception as exc:
        _mark_episode_failed(episode, exc)
        raise


@shared_task(bind=True)
def generate_clips_task(self, episode_id: int) -> int:
    episode = Episode.objects.select_related("series").get(pk=episode_id)
    try:
        episode.status = Episode.Status.ANIMATING
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])

        client = get_gpu_client()
        shots = list(episode.shots.order_by("order"))
        prev_shot: Shot | None = None

        for shot in shots:
            # Resumable: never redo finished shots
            if shot.clip and shot.status == Shot.Status.COMPLETED:
                prev_shot = shot
                continue

            shot.status = Shot.Status.ANIMATING
            shot.error_message = ""
            shot.save(update_fields=["status", "error_message", "updated_at"])

            try:
                # Same-scene continuity: use previous clip's last frame via ffmpeg
                if (
                    prev_shot is not None
                    and prev_shot.scene_id == shot.scene_id
                    and prev_shot.clip
                ):
                    start_image = extract_last_frame(prev_shot.clip.path)
                elif shot.keyframe:
                    start_image = _read_field_bytes(shot.keyframe)
                else:
                    raise RuntimeError(f"Shot {shot.order} has no keyframe to animate.")

                mp4_bytes = client.generate_clip(
                    prompt=shot.prompt,
                    start_image=start_image,
                )
                shot.clip.save(
                    f"shot_{shot.id}_clip.mp4", ContentFile(mp4_bytes), save=False
                )
                shot.status = Shot.Status.COMPLETED
                shot.save(update_fields=["clip", "status", "updated_at"])
                prev_shot = shot
            except Exception as shot_exc:
                shot.status = Shot.Status.FAILED
                shot.error_message = str(shot_exc)
                shot.save(update_fields=["status", "error_message", "updated_at"])
                raise

        return episode.id
    except Exception as exc:
        _mark_episode_failed(episode, exc)
        raise


@shared_task(bind=True)
def stitch_episode_task(self, episode_id: int) -> int:
    episode = Episode.objects.get(pk=episode_id)
    try:
        episode.status = Episode.Status.STITCHING
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])

        _stitch_episode_file(episode)
        episode.save(update_fields=["final_video", "updated_at"])
        return episode.id
    except Exception as exc:
        _mark_episode_failed(episode, exc)
        raise


@shared_task(bind=True)
def update_memory_task(self, episode_id: int) -> int:
    episode = Episode.objects.select_related("series").get(pk=episode_id)
    try:
        episode.status = Episode.Status.UPDATING_MEMORY
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])

        client = get_gpu_client()
        story_bible = build_story_bible(episode)
        memory = client.update_memory(story_bible, episode.script, episode.number)

        series = episode.series
        series.summary = memory.get("summary") or series.summary
        series.open_threads = memory.get("open_threads") or []
        series.save(update_fields=["summary", "open_threads", "updated_at"])

        for char_info in memory.get("new_characters") or []:
            name = (char_info.get("name") or "").strip()
            if not name:
                continue
            _get_or_create_character(
                series=series,
                name=name,
                look_description=char_info.get("look_description") or "",
                client=client,
                generate_ref=True,
            )

        # Guarantee every character in the series now has a reference image saved
        for char in series.characters.all():
            if not char.reference_image:
                png = client.generate_character_reference(
                    char.name, char.look_description, series.premise
                )
                char.reference_image.save(
                    f"char_{char.id}.png", ContentFile(png), save=True
                )

        episode.status = Episode.Status.COMPLETED
        episode.error_message = ""
        episode.save(update_fields=["status", "error_message", "updated_at"])
        return episode.id
    except Exception as exc:
        _mark_episode_failed(episode, exc)
        raise


@shared_task(bind=True)
def regenerate_shot_task(self, shot_id: int, regenerate_keyframe: bool = True) -> int:
    shot = Shot.objects.select_related("episode", "episode__series").prefetch_related(
        "characters"
    ).get(pk=shot_id)
    episode = shot.episode
    client = get_gpu_client()

    try:
        if regenerate_keyframe or not shot.keyframe:
            shot.status = Shot.Status.KEYFRAMING
            shot.error_message = ""
            shot.save(update_fields=["status", "error_message", "updated_at"])

            for char in shot.characters.all():
                if not char.reference_image:
                    png = client.generate_character_reference(
                        char.name, char.look_description, episode.series.premise
                    )
                    char.reference_image.save(
                        f"char_{char.id}.png", ContentFile(png), save=True
                    )

            ref_images = [
                {
                    "name": char.name,
                    "image_bytes": _read_field_bytes(char.reference_image),
                }
                for char in shot.characters.all()
                if char.reference_image
            ]
            png_bytes = client.generate_keyframe(
                prompt=shot.prompt,
                reference_images=ref_images,
            )
            shot.keyframe.save(
                f"shot_{shot.id}_keyframe.png", ContentFile(png_bytes), save=False
            )
            shot.status = Shot.Status.KEYFRAME_DONE
            shot.save(update_fields=["keyframe", "status", "updated_at"])

        shot.status = Shot.Status.ANIMATING
        shot.save(update_fields=["status", "updated_at"])

        prev_shot = (
            episode.shots.filter(order__lt=shot.order).order_by("-order").first()
        )
        if prev_shot is not None and prev_shot.scene_id == shot.scene_id and prev_shot.clip:
            start_image = extract_last_frame(prev_shot.clip.path)
        else:
            start_image = _read_field_bytes(shot.keyframe)

        mp4_bytes = client.generate_clip(prompt=shot.prompt, start_image=start_image)
        shot.clip.save(f"shot_{shot.id}_clip.mp4", ContentFile(mp4_bytes), save=False)
        shot.status = Shot.Status.COMPLETED
        shot.error_message = ""
        shot.save(update_fields=["clip", "status", "error_message", "updated_at"])

        # Re-stitch if all shots are completed and episode already had a final video or completed status
        all_done = not episode.shots.exclude(status=Shot.Status.COMPLETED).exists()
        if all_done and (
            episode.status in (Episode.Status.COMPLETED, Episode.Status.STITCHING)
            or bool(episode.final_video)
        ):
            _stitch_episode_file(episode)
            episode.save(update_fields=["final_video", "updated_at"])

        return shot.id
    except Exception as exc:
        shot.status = Shot.Status.FAILED
        shot.error_message = str(exc)
        shot.save(update_fields=["status", "error_message", "updated_at"])
        raise


def start_episode_generation(episode: Episode) -> str:
    async_res = generate_script_task.delay(episode.id)
    episode.celery_task_id = async_res.id or ""
    episode.save(update_fields=["celery_task_id", "updated_at"])
    return async_res.id or ""


def approve_episode_script(episode: Episode) -> str:
    workflow = chain(
        generate_keyframes_task.si(episode.id),
        generate_clips_task.si(episode.id),
        stitch_episode_task.si(episode.id),
        update_memory_task.si(episode.id),
    )
    async_res = workflow.apply_async()
    episode.celery_task_id = async_res.id or ""
    episode.save(update_fields=["celery_task_id", "updated_at"])
    return async_res.id or ""


def resume_episode_pipeline(episode: Episode) -> str:
    """Resume a failed or interrupted episode from the earliest incomplete stage."""
    if not episode.script or not episode.shots.exists():
        return start_episode_generation(episode)

    if episode.status == Episode.Status.REVIEW:
        return approve_episode_script(episode)

    tasks_to_run = []
    shots = list(episode.shots.order_by("order"))
    needs_keyframes = any(
        not s.keyframe
        or s.status in (Shot.Status.PENDING, Shot.Status.KEYFRAMING, Shot.Status.FAILED)
        for s in shots
    )
    needs_clips = any(not s.clip or s.status != Shot.Status.COMPLETED for s in shots)

    if needs_keyframes:
        tasks_to_run.append(generate_keyframes_task.si(episode.id))
    if needs_keyframes or needs_clips:
        tasks_to_run.append(generate_clips_task.si(episode.id))
    if needs_keyframes or needs_clips or not episode.final_video:
        tasks_to_run.append(stitch_episode_task.si(episode.id))
    if episode.status != Episode.Status.COMPLETED:
        tasks_to_run.append(update_memory_task.si(episode.id))

    if not tasks_to_run:
        return ""

    async_res = chain(*tasks_to_run).apply_async()
    episode.celery_task_id = async_res.id or ""
    episode.save(update_fields=["celery_task_id", "updated_at"])
    return async_res.id or ""
