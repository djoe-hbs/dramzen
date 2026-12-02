from django.db import models


def character_ref_upload_to(instance: "Character", filename: str) -> str:
    return f"series/{instance.series_id}/characters/{filename}"


def shot_keyframe_upload_to(instance: "Shot", filename: str) -> str:
    return f"episodes/{instance.episode_id}/keyframes/{filename}"


def shot_clip_upload_to(instance: "Shot", filename: str) -> str:
    return f"episodes/{instance.episode_id}/clips/{filename}"


def episode_video_upload_to(instance: "Episode", filename: str) -> str:
    return f"episodes/{instance.id}/final/{filename}"


class Series(models.Model):
    title = models.CharField(max_length=200)
    premise = models.TextField()
    summary = models.TextField(blank=True, default="")
    open_threads = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "series"

    def __str__(self) -> str:
        return self.title


class Character(models.Model):
    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="characters")
    name = models.CharField(max_length=120)
    look_description = models.TextField()
    reference_image = models.ImageField(
        upload_to=character_ref_upload_to, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        unique_together = [("series", "name")]

    def __str__(self) -> str:
        return f"{self.name} ({self.series.title})"


class Episode(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SCRIPTING = "scripting", "Scripting"
        REVIEW = "review", "Awaiting Review"
        KEYFRAMING = "keyframing", "Generating Keyframes"
        ANIMATING = "animating", "Animating Clips"
        STITCHING = "stitching", "Stitching Video"
        UPDATING_MEMORY = "updating_memory", "Updating Memory"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="episodes")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=255, blank=True, default="")
    script = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=32, choices=Status.choices, default=Status.PENDING
    )
    final_video = models.FileField(
        upload_to=episode_video_upload_to, null=True, blank=True
    )
    error_message = models.TextField(blank=True, default="")
    celery_task_id = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["number"]
        unique_together = [("series", "number")]

    def __str__(self) -> str:
        return f"{self.series.title} - Ep {self.number}"


class Shot(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        KEYFRAMING = "keyframing", "Keyframing"
        KEYFRAME_DONE = "keyframe_done", "Keyframe Ready"
        ANIMATING = "animating", "Animating"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    episode = models.ForeignKey(Episode, on_delete=models.CASCADE, related_name="shots")
    order = models.PositiveIntegerField()
    scene_id = models.CharField(max_length=64)
    prompt = models.TextField()
    characters = models.ManyToManyField(Character, blank=True, related_name="shots")
    keyframe = models.ImageField(
        upload_to=shot_keyframe_upload_to, null=True, blank=True
    )
    clip = models.FileField(upload_to=shot_clip_upload_to, null=True, blank=True)
    status = models.CharField(
        max_length=32, choices=Status.choices, default=Status.PENDING
    )
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order"]
        unique_together = [("episode", "order")]

    def __str__(self) -> str:
        return f"Ep {self.episode.number} Shot {self.order} ({self.scene_id})"
