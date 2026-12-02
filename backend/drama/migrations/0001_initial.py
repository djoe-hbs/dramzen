from django.db import migrations, models
import django.db.models.deletion
import drama.models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Series",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("title", models.CharField(max_length=200)),
                ("premise", models.TextField()),
                ("summary", models.TextField(blank=True, default="")),
                ("open_threads", models.JSONField(blank=True, default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name_plural": "series",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="Character",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=120)),
                ("look_description", models.TextField()),
                (
                    "reference_image",
                    models.ImageField(
                        blank=True,
                        null=True,
                        upload_to=drama.models.character_ref_upload_to,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "series",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="characters",
                        to="drama.series",
                    ),
                ),
            ],
            options={
                "ordering": ["id"],
                "unique_together": {("series", "name")},
            },
        ),
        migrations.CreateModel(
            name="Episode",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("number", models.PositiveIntegerField()),
                ("title", models.CharField(blank=True, default="", max_length=255)),
                ("script", models.TextField(blank=True, default="")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("scripting", "Scripting"),
                            ("review", "Awaiting Review"),
                            ("keyframing", "Generating Keyframes"),
                            ("animating", "Animating Clips"),
                            ("stitching", "Stitching Video"),
                            ("updating_memory", "Updating Memory"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=32,
                    ),
                ),
                (
                    "final_video",
                    models.FileField(
                        blank=True,
                        null=True,
                        upload_to=drama.models.episode_video_upload_to,
                    ),
                ),
                ("error_message", models.TextField(blank=True, default="")),
                (
                    "celery_task_id",
                    models.CharField(blank=True, default="", max_length=128),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "series",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="episodes",
                        to="drama.series",
                    ),
                ),
            ],
            options={
                "ordering": ["number"],
                "unique_together": {("series", "number")},
            },
        ),
        migrations.CreateModel(
            name="Shot",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("order", models.PositiveIntegerField()),
                ("scene_id", models.CharField(max_length=64)),
                ("prompt", models.TextField()),
                (
                    "keyframe",
                    models.ImageField(
                        blank=True,
                        null=True,
                        upload_to=drama.models.shot_keyframe_upload_to,
                    ),
                ),
                (
                    "clip",
                    models.FileField(
                        blank=True,
                        null=True,
                        upload_to=drama.models.shot_clip_upload_to,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("keyframing", "Keyframing"),
                            ("keyframe_done", "Keyframe Ready"),
                            ("animating", "Animating"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("error_message", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "characters",
                    models.ManyToManyField(
                        blank=True, related_name="shots", to="drama.character"
                    ),
                ),
                (
                    "episode",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="shots",
                        to="drama.episode",
                    ),
                ),
            ],
            options={
                "ordering": ["order"],
                "unique_together": {("episode", "order")},
            },
        ),
    ]
