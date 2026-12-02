import base64
import io
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app as gpu_app
from model_manager import SingleModelManager, build_reference_canvas


def _make_png_b64() -> str:
    img = Image.new("RGB", (64, 64), (10, 120, 220))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_build_reference_canvas_single_and_multi():
    im1 = Image.new("RGB", (100, 100), (255, 0, 0))
    im2 = Image.new("RGB", (100, 100), (0, 255, 0))
    single = build_reference_canvas([("Alice", im1)])
    assert single.size == (100, 100)

    multi = build_reference_canvas([("Alice", im1), ("Bob", im2)])
    assert multi.size == (1024, 512)


def test_single_model_manager_unloads_previous_model():
    mgr = SingleModelManager()
    unloaded = []

    class DummyModel:
        def __init__(self, name):
            self.name = name

        def to(self, device):
            unloaded.append((self.name, device))

    with patch.object(mgr, "_load_llm", return_value=(DummyModel("tok"), DummyModel("llm"))), patch.object(
        mgr, "_load_image", return_value=DummyModel("flux")
    ):
        mgr._ensure_model("llm")
        assert mgr.loaded_kind == "llm"

        mgr._ensure_model("image")
        assert mgr.loaded_kind == "image"
        assert ("llm", "cpu") in unloaded


def test_gpu_server_auth_and_async_jobs(tmp_path):
    gpu_app.API_KEY = "test-secret"
    gpu_app.OUTPUT_DIR = tmp_path
    gpu_app.JOBS.clear()
    gpu_app.FILES.clear()

    client = TestClient(gpu_app.app)

    # /health works without auth
    health = client.get("/health")
    assert health.status_code == 200
    assert "loaded_model" in health.json()

    # Protected endpoints require Bearer token
    unauth = client.post("/llm/generate", json={"prompt": "hi"})
    assert unauth.status_code == 401

    headers = {"Authorization": "Bearer test-secret"}

    with patch.object(gpu_app.manager, "run_llm", return_value='{"title": "Ep 1"}'):
        res = client.post("/llm/generate", json={"prompt": "hello"}, headers=headers)
        assert res.status_code == 202
        job_id = res.json()["job_id"]

        for _ in range(20):
            job = client.get(f"/jobs/{job_id}", headers=headers).json()
            if job["status"] == "completed":
                break
            time.sleep(0.02)
        assert job["status"] == "completed"
        assert job["result"]["text"] == '{"title": "Ep 1"}'

    def fake_run_image(prompt, reference_images, output_path: Path, **kwargs):
        Image.new("RGB", (64, 64), (200, 40, 40)).save(output_path, format="PNG")
        return output_path

    with patch.object(gpu_app.manager, "run_image", side_effect=fake_run_image):
        res = client.post(
            "/image/keyframe",
            json={
                "prompt": "noir alley",
                "reference_images": [{"name": "Elena", "image_b64": _make_png_b64()}],
            },
            headers=headers,
        )
        assert res.status_code == 202
        job_id = res.json()["job_id"]
        for _ in range(20):
            job = client.get(f"/jobs/{job_id}", headers=headers).json()
            if job["status"] == "completed":
                break
            time.sleep(0.02)
        assert job["status"] == "completed"
        file_id = job["result"]["file_id"]

        dl = client.get(f"/files/{file_id}", headers=headers)
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "image/png"
