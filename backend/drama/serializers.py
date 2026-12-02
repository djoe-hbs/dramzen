from rest_framework import serializers
from .models import Character, Episode, Series, Shot


class CharacterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Character
        fields = [
            "id",
            "series",
            "name",
            "look_description",
            "reference_image",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "series", "created_at", "updated_at"]


class CharacterBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Character
        fields = ["id", "name", "reference_image"]


class ShotSerializer(serializers.ModelSerializer):
    characters_detail = CharacterBriefSerializer(
        source="characters", many=True, read_only=True
    )
    characters = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Character.objects.all(), required=False
    )

    class Meta:
        model = Shot
        fields = [
            "id",
            "episode",
            "order",
            "scene_id",
            "prompt",
            "characters",
            "characters_detail",
            "keyframe",
            "clip",
            "status",
            "error_message",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "episode",
            "keyframe",
            "clip",
            "status",
            "error_message",
            "created_at",
            "updated_at",
        ]


def compute_episode_progress(episode: Episode) -> dict:
    shots = list(episode.shots.all())
    total = len(shots)
    keyframes_done = sum(
        1
        for s in shots
        if s.keyframe
        and s.status
        in (Shot.Status.KEYFRAME_DONE, Shot.Status.ANIMATING, Shot.Status.COMPLETED)
    )
    clips_done = sum(
        1 for s in shots if s.clip and s.status == Shot.Status.COMPLETED
    )

    status_weights = {
        Episode.Status.PENDING: 0,
        Episode.Status.SCRIPTING: 10,
        Episode.Status.REVIEW: 25,
        Episode.Status.KEYFRAMING: 25 + int(30 * (keyframes_done / max(1, total))),
        Episode.Status.ANIMATING: 55 + int(30 * (clips_done / max(1, total))),
        Episode.Status.STITCHING: 90,
        Episode.Status.UPDATING_MEMORY: 95,
        Episode.Status.COMPLETED: 100,
    }
    if episode.status == Episode.Status.FAILED:
        pct = 25 + int(60 * ((keyframes_done + clips_done) / max(1, 2 * total)))
    else:
        pct = status_weights.get(episode.status, 0)

    return {
        "total_shots": total,
        "keyframes_done": keyframes_done,
        "clips_done": clips_done,
        "percent": min(100, pct),
    }


class EpisodeSummarySerializer(serializers.ModelSerializer):
    progress = serializers.SerializerMethodField()

    class Meta:
        model = Episode
        fields = [
            "id",
            "series",
            "number",
            "title",
            "status",
            "final_video",
            "error_message",
            "progress",
            "created_at",
            "updated_at",
        ]

    def get_progress(self, obj: Episode) -> dict:
        return compute_episode_progress(obj)


class EpisodeDetailSerializer(serializers.ModelSerializer):
    shots = ShotSerializer(many=True, read_only=True)
    progress = serializers.SerializerMethodField()
    series_title = serializers.CharField(source="series.title", read_only=True)

    class Meta:
        model = Episode
        fields = [
            "id",
            "series",
            "series_title",
            "number",
            "title",
            "script",
            "status",
            "final_video",
            "error_message",
            "progress",
            "shots",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "series",
            "number",
            "status",
            "final_video",
            "error_message",
            "created_at",
            "updated_at",
        ]

    def get_progress(self, obj: Episode) -> dict:
        return compute_episode_progress(obj)


class InitialCharacterInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    look_description = serializers.CharField()


class SeriesListSerializer(serializers.ModelSerializer):
    episode_count = serializers.IntegerField(source="episodes.count", read_only=True)
    character_count = serializers.IntegerField(source="characters.count", read_only=True)
    initial_characters = InitialCharacterInputSerializer(
        many=True, write_only=True, required=False
    )

    class Meta:
        model = Series
        fields = [
            "id",
            "title",
            "premise",
            "summary",
            "open_threads",
            "episode_count",
            "character_count",
            "initial_characters",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def create(self, validated_data):
        initial_chars = validated_data.pop("initial_characters", [])
        series = Series.objects.create(**validated_data)
        for char_data in initial_chars:
            Character.objects.create(
                series=series,
                name=char_data["name"].strip(),
                look_description=char_data["look_description"],
            )
        return series


class SeriesDetailSerializer(serializers.ModelSerializer):
    characters = CharacterSerializer(many=True, read_only=True)
    episodes = EpisodeSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Series
        fields = [
            "id",
            "title",
            "premise",
            "summary",
            "open_threads",
            "characters",
            "episodes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
