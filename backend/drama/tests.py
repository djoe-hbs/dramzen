import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.core.files.base import ContentFile
from django.test import override_settings
from rest_framework.test import APITestCase

from drama.gpu_client import GPUClient, MockGPUClient, get_gpu_client
from drama.models import Character, Episode, Series, Shot
from drama.tasks import generate_clips_task, generate_keyframes_task


@override_settings(
    CELERY_TASK_ALWAYS_EAGER=True,
    CELERY_TASK_EAGER_PROPAGATES=True,
    GPU_SERVER_URL="",
    MOCK_CLIP_DURATION=0.6,
    MOCK_WAIT_SECONDS=0.0,
)
class PipelineMockTests(APITestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._media_tmp = Path(self._tmpdir.name)

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_gpu_client_factory_switches_by_env(self):
        with override_settings(GPU_SERVER_URL=""):
            self.assertIsInstance(get_gpu_client(), MockGPUClient)

        with override_settings(GPU_SERVER_URL="http://vast-box:8000", GPU_API_KEY="secret"):
            client = get_gpu_client()
            self.assertIsInstance(client, GPUClient)
            self.assertEqual(client.base_url, "http://vast-box:8000")
            self.assertEqual(
                client.session.headers.get("Authorization"), "Bearer secret"
            )

    def test_full_3_episode_series_pipeline_in_mock_mode(self):
        with override_settings(MEDIA_ROOT=self._media_tmp):
            # 1. Create series with initial characters
            resp = self.client.post(
                "/api/series/",
                {
                    "title": "Neon Ledger",
                    "premise": "Two estranged hackers uncover a citywide financial blackmail ring.",
                    "initial_characters": [
                        {
                            "name": "Elena",
                            "look_description": "Silver bob haircut, sleek black techwear coat",
                        },
                        {
                            "name": "Marcus",
                            "look_description": "Scarred jawline, leather jacket, warm amber eyes",
                        },
                    ],
                },
                format="json",
            )
            self.assertEqual(resp.status_code, 201, resp.content)
            series_id = resp.data["id"]

            # Run 3 episodes sequentially
            for ep_num in (1, 2, 3):
                gen_resp = self.client.post(
                    f"/api/series/{series_id}/episodes/generate/"
                )
                self.assertEqual(gen_resp.status_code, 202, gen_resp.content)
                ep_id = gen_resp.data["id"]

                # Should pause at REVIEW gate
                ep = Episode.objects.get(pk=ep_id)
                self.assertEqual(ep.number, ep_num)
                self.assertEqual(ep.status, Episode.Status.REVIEW)
                shot_count = ep.shots.count()
                self.assertGreaterEqual(shot_count, 8)
                self.assertLessEqual(shot_count, 15)

                # Edit first shot prompt during review gate
                first_shot = ep.shots.order_by("order").first()
                edit_resp = self.client.patch(
                    f"/api/shots/{first_shot.id}/",
                    {"prompt": f"Edited prompt for Ep {ep_num} Shot 1"},
                    format="json",
                )
                self.assertEqual(edit_resp.status_code, 200)

                # Approve script -> triggers keyframes, clips, stitch, memory update
                app_resp = self.client.post(f"/api/episodes/{ep_id}/approve/", {}, format="json")
                self.assertEqual(app_resp.status_code, 202, app_resp.content)

                ep.refresh_from_db()
                self.assertEqual(ep.status, Episode.Status.COMPLETED)
                self.assertTrue(bool(ep.final_video))
                self.assertTrue(Path(ep.final_video.path).exists())
                self.assertGreater(Path(ep.final_video.path).stat().st_size, 1000)

                # Verify all shots have keyframes and clips
                for s in ep.shots.all():
                    self.assertEqual(s.status, Shot.Status.COMPLETED)
                    self.assertTrue(bool(s.keyframe))
                    self.assertTrue(bool(s.clip))

                # Check download endpoint
                dl_resp = self.client.get(f"/api/episodes/{ep_id}/download/")
                self.assertEqual(dl_resp.status_code, 200)
                self.assertEqual(dl_resp["Content-Type"], "video/mp4")

            # Verify story bible memory evolved and new characters got reference images
            series = Series.objects.get(pk=series_id)
            self.assertIn("Episode 1", series.summary)
            self.assertIn("Episode 3", series.summary)
            self.assertGreater(len(series.open_threads), 0)
            self.assertGreater(series.characters.count(), 2)
            for char in series.characters.all():
                self.assertTrue(bool(char.reference_image))

    def test_resumability_never_redoes_finished_shots(self):
        with override_settings(MEDIA_ROOT=self._media_tmp):
            series = Series.objects.create(title="Resume Test", premise="Test premise")
            char = Character.objects.create(
                series=series, name="Ava", look_description="Red scarf"
            )
            ep = Episode.objects.create(
                series=series,
                number=1,
                title="Ep 1",
                script="Script body",
                status=Episode.Status.KEYFRAMING,
            )

            mock_client = MockGPUClient(clip_duration=0.6, wait_seconds=0.0)
            png_bytes = mock_client.generate_character_reference("Ava", "Red scarf")
            char.reference_image.save("ava.png", ContentFile(png_bytes), save=True)
            mp4_bytes = mock_client.generate_clip("init", png_bytes)

            # Shot 1 already completed
            s1 = Shot.objects.create(
                episode=ep,
                order=1,
                scene_id="S1",
                prompt="Shot 1",
                status=Shot.Status.COMPLETED,
            )
            s1.characters.add(char)
            s1.keyframe.save("s1.png", ContentFile(png_bytes), save=False)
            s1.clip.save("s1.mp4", ContentFile(mp4_bytes), save=False)
            s1.save()

            # Shot 2 only has keyframe done
            s2 = Shot.objects.create(
                episode=ep,
                order=2,
                scene_id="S1",
                prompt="Shot 2",
                status=Shot.Status.KEYFRAME_DONE,
            )
            s2.keyframe.save("s2.png", ContentFile(png_bytes), save=False)
            s2.save()

            # Shot 3 is pending
            s3 = Shot.objects.create(
                episode=ep,
                order=3,
                scene_id="S2",
                prompt="Shot 3",
                status=Shot.Status.PENDING,
            )

            with patch("drama.tasks.get_gpu_client", return_value=mock_client):
                with patch.object(
                    mock_client, "generate_keyframe", wraps=mock_client.generate_keyframe
                ) as spy_kf:
                    generate_keyframes_task(ep.id)
                    # Only Shot 3 needed a keyframe!
                    self.assertEqual(spy_kf.call_count, 1)

                with patch.object(
                    mock_client, "generate_clip", wraps=mock_client.generate_clip
                ) as spy_clip:
                    generate_clips_task(ep.id)
                    # Only Shot 2 and Shot 3 needed clips!
                    self.assertEqual(spy_clip.call_count, 2)

            s1.refresh_from_db()
            s2.refresh_from_db()
            s3.refresh_from_db()
            self.assertEqual(s1.status, Shot.Status.COMPLETED)
            self.assertEqual(s2.status, Shot.Status.COMPLETED)
            self.assertEqual(s3.status, Shot.Status.COMPLETED)

    def test_regenerate_single_shot_updates_only_target_and_restitches(self):
        with override_settings(MEDIA_ROOT=self._media_tmp):
            series = Series.objects.create(title="Regen Test", premise="Test")
            ep = Episode.objects.create(
                series=series, number=1, title="Ep 1", script="Script", status=Episode.Status.REVIEW
            )
            for i in (1, 2):
                Shot.objects.create(
                    episode=ep, order=i, scene_id="S1", prompt=f"Shot {i}"
                )

            self.client.post(f"/api/episodes/{ep.id}/approve/", {}, format="json")
            ep.refresh_from_db()
            self.assertEqual(ep.status, Episode.Status.COMPLETED)

            s1 = ep.shots.get(order=1)
            s2 = ep.shots.get(order=2)
            s1_old_kf = s1.keyframe.name

            regen_resp = self.client.post(
                f"/api/shots/{s2.id}/regenerate/",
                {"prompt": "Updated Shot 2 dramatic close-up"},
                format="json",
            )
            self.assertEqual(regen_resp.status_code, 202)
            s1.refresh_from_db()
            s2.refresh_from_db()
            self.assertEqual(s1.keyframe.name, s1_old_kf)
            self.assertEqual(s2.prompt, "Updated Shot 2 dramatic close-up")
            self.assertEqual(s2.status, Shot.Status.COMPLETED)

    def test_remote_gpu_client_job_polling_and_download(self):
        client = GPUClient(
            base_url="http://gpu-box:8000", api_key="test-token", poll_interval=0.01
        )
        post_resp = MagicMock(ok=True)
        post_resp.json.return_value = {"job_id": "job-123"}

        poll_pending = MagicMock(ok=True)
        poll_pending.json.return_value = {"job_id": "job-123", "status": "running"}

        poll_done = MagicMock(ok=True)
        poll_done.json.return_value = {
            "job_id": "job-123",
            "status": "completed",
            "result": {"file_id": "file-999"},
        }

        file_resp = MagicMock(ok=True, content=b"PNGDATA")

        with patch.object(client.session, "post", return_value=post_resp), patch.object(
            client.session, "get", side_effect=[poll_pending, poll_done, file_resp]
        ):
            out = client.generate_keyframe("hero shot", [])
            self.assertEqual(out, b"PNGDATA")
